"""Online authoring: one recoverable checkout and one immutable browser approval."""

import asyncio
import json
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from toxtempassistant_core import load, verify
from toxtempassistant_core.matching import similarity
from toxtempassistant_core.problems import Problem

from . import reviewer, sessions
from .connected import payload
from .contract import validate_account
from .recovery import DesktopServer
from .sync import ReviewQueue


@dataclass
class Pending:
    path: str
    body: dict
    decision: Future[bool]


class Authoring:
    def __init__(
        self,
        server: DesktopServer,
        fetch: Callable[[str], dict],
        post: Callable[[str, dict], dict],
    ):
        self.context = server.working
        self.fetch = fetch
        self.post = post
        self.temp: sessions.Checkout | None = None
        self.queue: ReviewQueue | None = None
        self.pending: Pending | None = None
        for method in (
            self.list_online_isa,
            self.create_online_record,
            self.review_online_creation,
            self.discard_online_creation,
            self.list_online_sessions,
            self.prepare_online_assay,
            self.submit_online_answers,
            self.check_online_write,
            self.pause_online_work,
            self.discard_online_work,
        ):
            server.tool()(method)

    def reset(self) -> None:
        if self.queue:
            self.queue.stop()
            self.queue = None
        self.context.sync_status = {}
        if self.pending:
            self.pending.decision.cancel()
            self.pending = None
        self.context.awaiting = False
        self.context.staged_creation.clear()
        self.context.checkout = ""
        self.context.editable = False
        if self.temp:
            self.temp.lease.close()
            self.temp = None

    def target(self, draft_id: str) -> Path:
        if not self.temp or draft_id != self.context.checkout:
            raise Problem(
                "unknown_checkout",
                "Not the current online workspace.",
                "Get the active draft_id from get_working_context. Never use a local draft ID.",
            )
        return self.temp.folder

    def pause_online_work(self, draft_id: str) -> dict:
        """Leave the online session without deleting the working copy or uploading proposals."""
        self.target(draft_id)
        self.reset()
        return {
            "paused": True,
            "session_id": draft_id,
            "next": "Open the original assay and explicitly resume this session when ready.",
        }

    def discard_online_work(self, draft_id: str) -> dict:
        """Ask the researcher in the browser before deleting this local working copy."""
        state = load(self.target(draft_id))
        return self.preview(
            "discard",
            {
                "discard": True,
                "session": draft_id,
                "unsaved": len(payload(state)["changes"]),
            },
            "Discard working copy",
            f"{state['title']} · {draft_id}",
        )

    def list_online_isa(self, query: str = "") -> dict:
        """List eligible investigation and study parents and questionnaire IDs. Rank all names; confirm ambiguous choices."""
        if len(query) > 255:
            raise Problem(
                "invalid_title", "Search text too long.", "Use at most 255 characters."
            )
        data = self.fetch("isa/")
        result: dict = {}
        for field in ("investigations", "studies", "assays", "questionnaires"):
            rows = data.get(field)
            if not isinstance(rows, list) or any(
                not isinstance(r, dict)
                or type(r.get("id")) is not int
                or not isinstance(r.get("title"), str)
                or (
                    field in ("studies", "investigations")
                    and type(r.get("can_create")) is not bool
                )
                or (field == "studies" and type(r.get("investigation_id")) is not int)
                or (field == "assays" and type(r.get("study_id")) is not int)
                for r in rows
            ):
                raise Problem(
                    "invalid_online_response",
                    "Cannot read ISA choices.",
                    "Check site version before authoring.",
                    user=True,
                )
            result[field] = sorted(
                [
                    {**row, "similarity": similarity(query, row["title"])[0]}
                    for row in rows
                ],
                key=lambda r: -r["similarity"],
            )
        return {
            **result,
            "next": "Show all relevant siblings including weak matches. Confirm non-exact choices. Use only parents with can_create=true. Never guess an ID.",
        }

    def preview(
        self,
        path: str,
        body: dict,
        title: str,
        context: str,
        comparison: list[dict] | None = None,
        snapshot: dict | None = None,
    ) -> dict:
        account = self.context.account["account_id"]
        identity = validate_account(self.fetch("me/?approval=1"))
        email = identity.get("author_email")
        permission = "create" if path in ("isa/", "discard-plan") else "drafts"
        if (
            identity["id"] != account
            or not identity["permissions"][permission]
            or not isinstance(email, str)
            or not email.strip()
            or "@" not in email
        ):
            raise Problem(
                "unverified_author",
                "Cannot verify the submitting account and email. Nothing was sent.",
                "Check the signed-in account and permissions, and confirm the website supports author identification before retrying.",
                user=True,
            )
        if comparison and snapshot is not None:
            folder = self.target(self.context.checkout)
            queue = ReviewQueue(self.context, folder, snapshot, self.post)
            self.queue = queue
            self.context.awaiting = True
            try:
                reviewer.review_answers(
                    f"{self.context.origin} · Account {account} · {context}",
                    email,
                    comparison,
                    queue,
                )
            except Exception:
                queue.stop()
                self.context.awaiting = False
                self.queue = None
                raise
            return {
                "pending": True,
                "next_tool": "check_online_write",
                "next": "Review in the browser. Approval saves automatically. Poll only for status.",
            }
        future = reviewer.confirm_write(
            f"{self.context.origin} · Account {account} · {context}",
            title,
            json.dumps(body, indent=2, ensure_ascii=False),
            comparison,
            email,
        )
        self.pending = Pending(path, body, future)
        self.context.awaiting = True
        return {
            "pending": True,
            "next_tool": "check_online_write",
            "next": "Wait for browser approval by calling check_online_write. No data sent yet. Never approve on behalf of the researcher.",
        }

    def create_online_record(
        self,
        level: str,
        title: str,
        description: str = "",
        parent_id: int = 0,
        question_set_id: int = 0,
        new_investigation: str = "",
        new_study: str = "",
        create_now: bool = False,
    ) -> dict:
        """Use create_now=true only for explicit creation requests; otherwise stage on this computer. For a new hierarchy pass level=assay with new_investigation and new_study in one call. parent_id identifies the existing parent of the first new level."""
        if (
            level not in ("investigation", "study", "assay")
            or any(
                not name.strip() or len(name) > 255
                for name in [title] + [n for n in (new_study, new_investigation) if n]
            )
            or len(description) > 10000
            or parent_id < 0
            or question_set_id < 0
            or (
                level == "investigation" and (new_investigation or new_study or parent_id)
            )
            or (level == "study" and new_study)
            or (level == "assay" and new_investigation and not new_study)
            or (level != "investigation" and bool(parent_id) == bool(new_investigation))
            or (level == "assay") != bool(question_set_id)
            or (level == "assay" and not description.strip())
        ):
            raise Problem(
                "invalid_creation",
                "Incomplete or inconsistent ISA plan.",
                "For an assay supply title, description and question_set_id. Use an existing study parent_id, new_study with an investigation parent_id, or both new_investigation and new_study. Do not create parents separately.",
            )
        body: dict = {
            "level": level,
            "title": title.strip(),
            "description": description.strip(),
        }
        if new_investigation:
            body["new_investigation"] = new_investigation.strip()
        if new_study:
            body["new_study"] = new_study.strip()
        if parent_id:
            body["parent_id"] = parent_id
        if question_set_id:
            body["question_set_id"] = question_set_id
        if create_now:
            self.creation_context(body)
            return self.send_creation(body)
        self.context.staged_creation = body
        return {
            "scope": "online",
            "staged": True,
            "plan": body.copy(),
            "next": "Tell the researcher this plan is prepared on this computer for this session. Nothing has been created online. When ready use review_online_creation once for the complete plan. The browser is the only approval; do not request a second chat confirmation.",
        }

    def discard_online_creation(self) -> dict:
        """Ask the researcher in the browser before discarding the staged plan."""
        return self.preview(
            "discard-plan",
            {"discard": True, "plan": self.context.staged_creation.copy()},
            "Discard staged plan",
            self.context.staged_creation["title"],
        )

    def review_online_creation(self) -> dict:
        """When ready, open a single browser approval for all staged ISA records. No changes before approval."""
        body = self.context.staged_creation.copy()
        context = self.creation_context(body)
        count = 1 + int("new_study" in body) + int("new_investigation" in body)
        heading = f"Create {count} records" if count > 1 else f"Create {body['level']}"
        return self.preview("isa/", body, heading, context)

    def creation_context(self, body: dict) -> str:
        """Validate existing parents and questionnaire before preview or direct creation."""
        level = body["level"]
        parent_id = body.get("parent_id")
        question_set_id = body.get("question_set_id")
        title = body["title"]
        data = self.list_online_isa(title)
        context = "New investigation"
        if parent_id:
            field = (
                "studies"
                if level == "assay" and not body.get("new_study")
                else "investigations"
            )
            parent = next(
                (
                    r
                    for r in data[field]
                    if r["id"] == parent_id and r.get("can_create") is True
                ),
                None,
            )
            if not parent:
                raise Problem(
                    "invalid_parent",
                    "Parent unavailable for creation.",
                    "Refresh list_online_isa and check permissions. Do not substitute a different parent.",
                    user=True,
                )
            label = "Existing study" if field == "studies" else "Existing investigation"
            context = f"{label}: {parent['title']} (#{parent_id})"
            if field == "studies":
                investigation = next(
                    (
                        r
                        for r in data["investigations"]
                        if r["id"] == parent["investigation_id"]
                    ),
                    None,
                )
                if investigation:
                    context = f"Investigation: {investigation['title']} (#{investigation['id']}) · {context}"
            body["parent_id"] = parent_id
        if question_set_id:
            questionnaire = next(
                (q for q in data["questionnaires"] if q["id"] == question_set_id), None
            )
            if not questionnaire:
                raise Problem(
                    "unknown_questionnaire",
                    "Questionnaire unavailable.",
                    "Refresh list_online_isa and select an offered questionnaire.",
                )
            context += f" · Questionnaire: {questionnaire['title']}"
            body["question_set_id"] = question_set_id
        return context

    def list_online_sessions(self) -> dict:
        """List recoverable sessions for the opened assay and account. Ask before resuming."""
        return {
            "sessions": sessions.available(
                self.context.origin,
                self.context.account["account_id"],
                self.context.selection["assay_id"],
            )
        }

    def prepare_online_assay(self, assay_id: int, resume_session: str = "") -> dict:
        """Start a private working copy. Only resume a session explicitly selected by the researcher."""
        if self.context.selection.get("assay_id") != assay_id:
            raise Problem(
                "wrong_assay",
                "Open this assay first.",
                "Use open_assay with the intended ID.",
            )
        data = self.fetch(f"assays/{assay_id}/")
        if (
            data.get("can_draft") is not True
            or data.get("id") != assay_id
            or not isinstance(data.get("review"), str)
            or not data["review"].startswith("/")
            or data["review"].startswith("//")
            or not data.get("template")
        ):
            self.context.editable = False
            raise Problem(
                "not_editable",
                "This assay cannot be drafted.",
                "Check permissions and protected demo status on the website.",
                user=True,
            )
        key = resume_session or uuid4().hex
        self.temp = sessions.Checkout(
            key,
            data,
            self.context.origin,
            self.context.account["account_id"],
            bool(resume_session),
        )
        self.context.checkout = key
        state = load(self.temp.folder)
        self.context.sync_status = {
            "state": "ready",
            "pending_review": len(payload(state)["changes"]),
            "last_sync": state.get("last_sync"),
            "pending_sync": 0,
        }
        return {
            "scope": "online",
            "draft_id": key,
            "assay_id": assay_id,
            "next": "Choose supporting documents with select_sources. Use get_template, read_source and save_answer, then submit_online_answers for browser review. Disconnecting or switching pauses work. Resume explicitly; approval is never replayed.",
        }

    def submit_online_answers(self, draft_id: str) -> dict:
        """Show the exact proposed text and revisions to the researcher before submitting draft answers."""
        folder = self.target(draft_id)
        state = load(folder)
        if "outgoing" in state:
            raise Problem(
                "reconciliation_required",
                "An earlier submission needs checking.",
                "Pause, check the website and explicitly resume before reviewing again.",
                user=True,
            )
        body = payload(state)
        if not body["changes"]:
            return {"saved": 0, "next": "No changed proposals to send."}
        for key in body["changes"]:
            verify(folder, state, state["answers"][key])
        remote = state["remote"]
        comparison = []
        for question in state["questions"]:
            key = question["id"]
            if key in body["changes"]:
                proposal = state["answers"][key]
                comparison.append(
                    {
                        "question": question["text"],
                        "previous": remote["answers"].get(key, {}).get("text", ""),
                        "proposed": proposal["text"],
                        "source": proposal["source"],
                        "quote": proposal["quote"],
                    }
                )
        return self.preview(
            f"assays/{remote['id']}/sync/",
            body,
            "Submit draft answers",
            f"{remote['title']} (assay #{remote['id']})",
            comparison,
            state,
        )

    async def check_online_write(self) -> dict:
        """Wait briefly for human approval. Submit a confirmed preview at most once, never retry an uncertain write."""
        if self.queue:
            queue = self.queue
            for _ in range(80):
                if queue.done.done():
                    break
                await asyncio.sleep(0.1)
            if not queue.done.done():
                return {
                    "pending": True,
                    "next_tool": "check_online_write",
                    "synchronisation": queue.status.copy(),
                }
            if self.queue is queue:
                self.queue = None
                self.context.awaiting = False
            if queue.done.cancelled():
                return {"cancelled": True}
            return queue.done.result()
        pending = self.pending
        if not pending:
            raise Problem(
                "no_preview",
                "No active preview.",
                "Check the online record; do not resubmit automatically.",
            )
        deadline = asyncio.get_running_loop().time() + 8
        while (
            not pending.decision.done() and asyncio.get_running_loop().time() < deadline
        ):
            await asyncio.sleep(0.1)
        if self.pending is not pending:
            return {
                "cancelled": True,
                "next": "Preview already closed. Check the online record.",
            }
        if not pending.decision.done():
            return {
                "pending": True,
                "next_tool": "check_online_write",
                "next": "Call check_online_write again while pending.",
            }
        self.pending = None
        self.context.awaiting = False
        if pending.decision.cancelled() or not pending.decision.result():
            return {
                "cancelled": True,
                "next": "Nothing sent. Stop and wait for the researcher.",
            }
        if pending.path == "discard-plan":
            self.context.staged_creation.clear()
            return {"discarded": True}
        if pending.path == "discard":
            folder = self.target(pending.body["session"])
            (folder / ".tta.json").unlink()
            self.reset()
            (folder / ".lease").unlink(missing_ok=True)
            if not any(folder.iterdir()):
                folder.rmdir()
            return {
                "discarded": True,
                "next": "Working copy removed. Original files and website records are unchanged.",
            }
        return self.send_creation(pending.body)

    def send_creation(self, body: dict) -> dict:
        """One POST; never retry an uncertain result."""
        self.context.staged_creation.clear()
        result = self.post("isa/", body)
        if type(result.get("id")) is not int or result.get("level") != body["level"]:
            raise Problem(
                "unknown_result",
                "Creation result unclear.",
                "Refresh online records before any retry.",
                user=True,
            )
        return {
            **result,
            "created": True,
            "next": "Open the new assay by ID or refresh list_online_isa.",
        }
