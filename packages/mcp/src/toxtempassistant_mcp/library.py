"""Private, per-user draft storage. Titles and tool arguments are never paths."""

import os
import re
import sys
from pathlib import Path
from uuid import uuid4

from toxtempassistant_core import export, initialize, load
from toxtempassistant_core.draft import local_title
from toxtempassistant_core.matching import LEVELS, search
from toxtempassistant_core.problems import Problem


def library() -> Path:
    override = os.environ.get("TOXTEMPASSISTANT_HOME")
    if override:
        home = Path(override).expanduser()
    elif sys.platform == "win32":
        home = Path(os.environ["LOCALAPPDATA"]) / "ToxTempAssistant"
    elif sys.platform == "darwin":
        home = Path.home() / "Library/Application Support/ToxTempAssistant"
    else:
        home = (
            Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
            / "toxtempassistant"
        )
    if not home.is_absolute():
        raise Problem(
            "invalid_library",
            "TOXTEMPASSISTANT_HOME is not absolute.",
            "Ask the researcher to set an absolute library path or remove the override and restart MCP.",
            user=True,
        )
    drafts = home / "drafts"
    drafts.mkdir(mode=0o700, parents=True, exist_ok=True)
    return drafts.resolve()


def allocate() -> Path:
    root = library() / uuid4().hex
    root.mkdir(mode=0o700)
    return root


def export_to(root: Path, directory: Path) -> Path:
    """Never overwrite documents in the user-selected destination."""
    if not directory.is_dir():
        raise Problem(
            "invalid_destination",
            "Export destination is no longer available.",
            "Ask the researcher to choose an existing writable folder.",
            user=True,
        )
    output = directory.resolve() / f"ToxTemp-{uuid4().hex[:10]}"
    output.mkdir(mode=0o700)
    export(root, load(root), destination=output)
    return output


def resolve(draft_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", draft_id):
        raise Problem(
            "unknown_draft",
            "Expected a 32-character draft ID, not a path or title.",
            "Call list_drafts and use the exact draft_id. If empty, ask before creating a draft with start_draft.",
        )
    root = library() / draft_id
    state = root / ".tta.json"
    if (
        root.is_symlink()
        or root.resolve() != root
        or state.is_symlink()
        or not state.is_file()
    ):
        raise Problem(
            "unknown_draft",
            "The draft is missing or not a regular managed draft.",
            "Call list_drafts to refresh IDs. If missing, ask the researcher to restore the original draft; do not recreate it automatically.",
        )
    return root


def summary(root: Path) -> dict:
    state = load(root)
    existing = (state["remote"] or {}).get("answers", {})
    filled = {
        key for key, value in existing.items() if value["text"] or value["abstained"]
    }
    return {
        "draft_id": root.name,
        "title": state["title"],
        "isa": state.get("isa"),
        "connected": state["remote"] is not None,
        "answered": len(filled.union(state["answers"])),
        "total": len(state["questions"]),
    }


def drafts(*, warnings: list[dict] | None = None) -> list[dict]:
    results = []
    for path in sorted(library().iterdir()):
        if not re.fullmatch(r"[a-f0-9]{32}", path.name):
            continue
        try:
            results.append(summary(resolve(path.name)))
        except (ValueError, KeyError, OSError, TypeError, AttributeError):
            if warnings is not None:
                warnings.append(
                    {
                        "draft_id": path.name,
                        "code": "unreadable_draft",
                        "message": "One local draft could not be listed.",
                        "next": "Use open_draft with this ID for details. Do not create a duplicate.",
                        "requires_user": True,
                    }
                )
    return results


def create_local(
    title: str,
    investigation: str,
    study: str,
    investigation_id: str,
    study_id: str,
    confirm_new: str = "",
) -> Path | dict:
    """Resolve parents top down; pause before allocating anything for an uncertain choice."""
    title = local_title(title)
    if (
        study_id
        and (study or investigation or investigation_id)
        or not study_id
        and (not study.strip() or bool(investigation.strip()) == bool(investigation_id))
    ):
        raise Problem(
            "missing_isa",
            "A local assay needs one investigation and one study.",
            "Call list_drafts. Ask which study_id to reuse, or supply a new study title with either investigation_id or a new investigation title. Never invent parents.",
            user=True,
        )
    records = drafts()
    if confirm_new and (
        confirm_new not in LEVELS
        or (confirm_new == "investigation" and (investigation_id or study_id))
        or (confirm_new == "study" and study_id)
    ):
        raise Problem(
            "invalid_confirmation",
            "Confirmation conflicts with the requested hierarchy.",
            "Retry without confirm_new. Confirm only the level the researcher chose to create separately.",
        )
    parent = ""
    for level, name, supplied in zip(
        LEVELS,
        (investigation, study, title),
        (investigation_id, study_id, ""),
        strict=True,
    ):
        if level == "investigation" and study_id:
            continue
        if supplied:
            parent = supplied
            continue
        local_title(name)
        if confirm_new == level:
            break
        result = search(records, level, name, parent)
        if not result["matches"]:
            break
        if not result["clear_id"] or level == "assay":
            return {
                **result,
                "created": False,
                "requires_user": True,
                "next": f'Show all {level} candidates, even weak matches. Ask the researcher to select an existing record or create a separate one. For reuse pass the chosen parent ID instead of its title (study_id alone replaces both parents); for an existing assay use open_draft. Only after explicit confirmation retry with confirm_new="{level}" for a separate record.',
            }
        parent = result["clear_id"]
        if level == "investigation":
            investigation_id = parent
        else:
            study_id = parent
    if study_id or investigation_id:
        level = "study" if study_id else "investigation"
        for item in records:
            isa = item["isa"]
            if not isa or isa[level]["id"] != (study_id or investigation_id):
                continue
            investigation = isa["investigation"]["title"]
            investigation_id = isa["investigation"]["id"]
            if study_id:
                study = isa["study"]["title"]
            break
        else:
            raise Problem(
                "unknown_parent",
                "No such local investigation or study.",
                "Refresh list_drafts and use the exact local ID from isa. Do not substitute an online ID or match by name.",
            )
    investigation = local_title(investigation)
    study = local_title(study)
    root = allocate()
    initialize(
        root,
        title,
        [],
        investigation=investigation,
        study=study,
        investigation_id=investigation_id,
        study_id=study_id,
    )
    return root
