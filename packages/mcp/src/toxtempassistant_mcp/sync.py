"""One review's immutable proposals; only browser decisions enqueue writes."""

import json
from collections.abc import Callable
from concurrent.futures import Future
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock, Timer
from time import monotonic
from uuid import uuid4

from toxtempassistant_core import load, verify, write
from toxtempassistant_core.draft import decide
from toxtempassistant_core.problems import Problem

from .connected import payload
from .sessions import matches
from .working import WorkingContext


class ReviewQueue:
    def __init__(
        self,
        context: WorkingContext,
        folder: Path,
        state: dict,
        post: Callable[[str, dict], dict],
    ):
        self.context = context
        self.folder = folder
        self.session = context.checkout
        self.account = context.account["account_id"]
        self.origin = context.origin
        self.assay = state["remote"]["id"]
        self.template = state["remote"]["template"]
        self.post = post
        self.proposals = state["answers"]
        self.changes = payload(state)["changes"]
        self.keys = [q["id"] for q in state["questions"] if q["id"] in self.changes]
        self.lock = RLock()
        self.queued: list[str] = []
        self.first = 0.0
        self.timer: Timer | None = None
        self.done: Future[dict] = Future()
        self.saved = 0
        self.closed = False
        self.status = context.sync_status
        self.status.pop("error", None)
        self.status.update(
            state="reviewing", pending_review=len(self.keys), pending_sync=0, synced=0
        )

    def stop(self) -> None:
        with self.lock:
            self.closed = True
            if self.timer:
                self.timer.cancel()
            self.done.cancel()

    def reject(self, index: int) -> None:
        with self.lock:
            if self.closed or self.done.done():
                raise ValueError("Review closed")
            key = self.keys[index]
            decide(self.folder, key, self.proposals[key], "reject")
            self.status["pending_review"] -= 1

    def schedule(self, delay: float) -> None:
        if self.timer:
            self.timer.cancel()
        timer = Timer(delay, lambda: self.flush(timer))
        self.timer = timer
        timer.daemon = True
        timer.start()

    def decide(self, selected: list[int], finish: bool) -> dict:
        with self.lock:
            if self.closed or self.done.done():
                return self.status.copy()
            now = monotonic()
            if not self.queued:
                self.first = now
            self.queued.extend(self.keys[i] for i in selected)
            self.status["pending_review"] -= len(selected)
            self.status.update(
                pending_sync=len(self.queued),
                state="queued" if self.queued else "reviewing",
            )
            self.closed = finish
            if finish or len(self.queued) >= 200:
                self.schedule(0)
            elif selected:
                self.schedule(min(10, max(0, self.first + 60 - now)))
            return self.status.copy()

    def flush(self, timer: Timer) -> None:
        with self.lock:
            if self.timer is not timer or self.done.done():
                return
            try:
                while self.queued:
                    self.status.update(state="saving")
                    keys = self.queued[:200]
                    self.save(keys)
                    del self.queued[: len(keys)]
                    self.saved += len(keys)
                    self.status.update(
                        state="saved", pending_sync=len(self.queued), synced=self.saved
                    )
                if self.closed:
                    self.status["state"] = "saved" if self.saved else "cancelled"
                    self.done.set_result(
                        {
                            "saved": self.saved,
                            "cancelled": not self.saved,
                            "pending_review": self.status["pending_review"],
                            "next": "Only approved drafts were saved. Formal acceptance is on the website.",
                        }
                    )
            except Exception as exc:  # noqa: BLE001 - always resolve the worker future safely
                if self.done.done():
                    return
                problem = (
                    exc
                    if isinstance(exc, Problem)
                    else Problem(
                        "sync_paused",
                        "Sync paused; local proposals retained.",
                        "Inspect the website before resuming. Do not retry automatically.",
                        user=True,
                    )
                )
                self.status.update(
                    state="conflict" if problem.code == "write_conflict" else "paused",
                    error=problem.code,
                )
                self.done.set_exception(problem)

    def save(self, keys: list[str]) -> None:
        state = load(self.folder)
        remote = state["remote"]
        current = payload(state)["changes"]
        if (
            self.context.scope != "online"
            or self.context.checkout != self.session
            or self.context.origin != self.origin
            or self.context.account.get("account_id") != self.account
            or not self.context.account.get("drafts")
            or not matches(remote, self.origin, self.account, self.assay, self.session)
            or remote["template"] != self.template
            or any(
                current.get(k) != self.changes[k]
                or state["answers"].get(k) != self.proposals[k]
                for k in keys
            )
        ):
            raise Problem(
                "changed_preview",
                "The approved snapshot changed.",
                "Review the new proposals before saving.",
            )
        for k in keys:
            verify(self.folder, state, state["answers"][k])
        body = {
            "session_uuid": self.session,
            "sync_uuid": uuid4().hex,
            "template": self.template,
            "changes": {k: self.changes[k] for k in keys},
        }
        state["outgoing"] = body
        write(self.folder / ".tta.json", json.dumps(state))
        revisions = self.post(f"assays/{self.assay}/sync/", body).get("revisions")
        if not isinstance(revisions, dict) or any(
            type(revisions.get(k)) is not int for k in keys
        ):
            raise Problem(
                "unknown_result",
                "Save result unclear.",
                "Check online before resuming.",
                user=True,
            )
        for k in keys:
            remote["answers"][k] = {
                **self.changes[k],
                "revision": revisions[k],
                "accepted": False,
                "linked": False,
            }
        del state["outgoing"]
        state["last_sync"] = datetime.now(UTC).isoformat()
        write(self.folder / ".tta.json", json.dumps(state))
        self.status.update(last_sync=state["last_sync"])
