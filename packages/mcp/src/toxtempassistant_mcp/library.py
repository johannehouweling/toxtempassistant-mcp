"""Private, per-user draft storage. Titles and tool arguments are never paths."""

import os
import re
import sys
from pathlib import Path
from uuid import uuid4

from toxtempassistant_core import export, load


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
        raise ValueError("Choose an absolute application data directory")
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
        raise ValueError("Select an existing destination directory")
    output = directory.resolve() / f"ToxTemp-{uuid4().hex[:10]}"
    output.mkdir(mode=0o700)
    export(root, load(root), destination=output)
    return output


def resolve(draft_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", draft_id):
        raise ValueError("Use a draft_id from list_drafts or start_draft")
    root = library() / draft_id
    state = root / ".tta.json"
    if (
        root.is_symlink()
        or root.resolve() != root
        or state.is_symlink()
        or not state.is_file()
    ):
        raise ValueError("Unknown draft")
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


def drafts() -> list[dict]:
    results = []
    for path in sorted(library().iterdir()):
        try:
            results.append(summary(resolve(path.name)))
        except (ValueError, KeyError, OSError, TypeError):
            continue  # A damaged or incomplete draft must not hide the rest.
    return results
