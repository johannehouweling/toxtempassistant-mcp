"""Private, per-user draft storage. Titles and tool arguments are never paths."""

import os
import re
import sys
from pathlib import Path
from uuid import uuid4

from toxtempassistant_core import export, load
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
