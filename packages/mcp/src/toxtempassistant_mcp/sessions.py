"""Private managed online checkouts, never local library drafts."""

import json
import sys
from pathlib import Path
from uuid import UUID

from toxtempassistant_core import initialize, load, write
from toxtempassistant_core.problems import Problem

from .connected import payload
from .library import library


def sessions() -> Path:
    root = library().parent / "sessions"
    root.mkdir(mode=0o700, exist_ok=True)
    return root


def matches(remote: dict, origin: str, account: int, assay: int, key: str) -> bool:
    return all(
        remote.get(k) == v
        for k, v in {
            "origin": origin,
            "account_id": account,
            "id": assay,
            "session_uuid": key,
        }.items()
    )


def available(origin: str, account: int, assay: int) -> list[dict]:
    result = []
    for folder in sessions().iterdir():
        if folder.is_symlink() or not folder.is_dir():
            continue
        try:
            state = load(folder)
            if matches(state["remote"] or {}, origin, account, assay, folder.name):
                result.append(
                    {
                        "session_id": folder.name,
                        "pending": len(payload(state)["changes"]),
                        "last_sync": state.get("last_sync"),
                    }
                )
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return result


class Checkout:
    def __init__(self, key: str, data: dict, origin: str, account: int, resume: bool):
        if UUID(key).hex != key:
            raise ValueError("Invalid session")
        self.folder = sessions() / key
        if not resume:
            self.folder.mkdir(mode=0o700)
        if self.folder.is_symlink() or not self.folder.is_dir():
            raise ValueError("Invalid session")
        # OS releases the lease on process exit, including a crash.
        self.lease = (self.folder / ".lease").open("a+b")
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(self.lease.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.lease.close()
            raise Problem(
                "session_busy",
                "Session already open.",
                "Close the other MCP session first.",
            ) from exc
        try:
            if not resume:
                initialize(
                    self.folder,
                    data["title"],
                    [],
                    dict(data, origin=origin, account_id=account, session_uuid=key),
                )
                return
            state = load(self.folder)
            remote = state["remote"] or {}
            if (
                not matches(remote, origin, account, data["id"], key)
                or remote["template"] != data["template"]
            ):
                raise Problem(
                    "wrong_session",
                    "Session destination changed.",
                    "Choose the original account, assay and questionnaire.",
                )
            # Reconcile a lost receipt, but never rebase a proposal onto a different answer silently.
            changes = payload(state)["changes"]
            for q in state["answers"].keys() - changes.keys():
                if remote["answers"].get(q) != data["answers"].get(q):
                    del state["answers"][q]
            for q, change in changes.items():
                live = data["answers"].get(q, {})
                if (
                    live.get("accepted")
                    or live.get("linked")
                    or (
                        live.get("revision") != change["revision"]
                        and any(live.get(k) != change[k] for k in ("text", "abstained"))
                    )
                ):
                    raise Problem(
                        "write_conflict",
                        "The online answer changed.",
                        "Check the website before preparing a fresh session. The saved copy is unchanged.",
                        user=True,
                    )
            state.pop("outgoing", None)
            remote["answers"] = data["answers"]
            write(self.folder / ".tta.json", json.dumps(state))
        except Exception:
            self.lease.close()
            raise
