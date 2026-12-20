"""Online authoring: one temporary checkout and one immutable browser approval."""

import asyncio
import json
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from toxtempassistant_core import initialize, load, verify, write
from toxtempassistant_core.matching import similarity
from toxtempassistant_core.problems import Problem

from . import reviewer
from .connected import payload
from .contract import validate_account
from .recovery import DesktopServer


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
        self.temp: TemporaryDirectory[str] | None = None
        self.pending: Pending | None = None
        for method in (
            self.list_online_isa,
            self.create_online_record,
            self.prepare_online_assay,
            self.submit_online_answers,
            self.check_online_write,
            self.discard_online_work,
        ):
            server.tool()(method)

    def reset(self) -> None:
        if self.pending:
            self.pending.decision.cancel()
            self.pending = None
        self.context.awaiting = False
        self.context.checkout = ""
        self.context.editable = False
        if self.temp:
            self.temp.cleanup()
            self.temp = None

    def target(self, draft_id: str) -> Path:
        if not self.temp or draft_id != self.context.checkout:
            raise Problem(
                "unknown_checkout",
                "Not the current online workspace.",
                "Get the active draft_id from get_working_context. Never use a local draft ID.",
            )
        return Path(self.temp.name) / draft_id

    def discard_online_work(self, draft_id: str) -> dict:
        """Discard unsubmitted work only on explicit request. Does not modify the website."""
        self.target(draft_id)
        self.reset()
        return {
            "discarded": True,
            "next": "Open the online assay again for a fresh snapshot.",
        }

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
    ) -> dict:
        account = self.context.account["account_id"]
        identity = validate_account(self.fetch("me/?approval=1"))
        email = identity.get("author_email")
        permission = "create" if path == "isa/" else "drafts"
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
    ) -> dict:
        """Preview one new investigation, study or assay. Use list_online_isa for IDs. Assays require a description and questionnaire. Browser approval required."""
        if (
            level not in ("investigation", "study", "assay")
            or not title.strip()
            or len(title) > 255
            or len(description) > 10000
            or (level == "investigation") != (parent_id == 0)
            or (level == "assay") != (question_set_id != 0)
            or (level == "assay" and not description.strip())
        ):
            raise Problem(
                "invalid_creation",
                "Incomplete or inconsistent ISA fields.",
                "Supply a title. Studies need an investigation parent_id. Assays need a study parent_id, description and question_set_id. Use list_online_isa.",
            )
        data = self.list_online_isa(title)
        body: dict = {
            "level": level,
            "title": title.strip(),
            "description": description.strip(),
        }
        context = "New investigation"
        if parent_id:
            field = "studies" if level == "assay" else "investigations"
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
            context = f"Parent: {parent['title']} (#{parent_id})"
            if level == "assay":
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
        return self.preview("isa/", body, f"Create {level}", context)

    def prepare_online_assay(self, assay_id: int) -> dict:
        """Prepare a private, session-only workspace for the opened editable online assay."""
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
        temp = TemporaryDirectory(prefix="tta-online-")
        key = uuid4().hex
        initialize(Path(temp.name) / key, data["title"], [], data)
        self.temp = temp
        self.context.checkout = key
        return {
            "scope": "online",
            "draft_id": key,
            "assay_id": assay_id,
            "next": "Choose supporting documents with select_sources. Use get_template, read_source and save_answer, then submit_online_answers for browser review. Temporary proposals are discarded on disconnect, switch or restart.",
        }

    def submit_online_answers(self, draft_id: str) -> dict:
        """Show the exact proposed text and revisions to the researcher before submitting draft answers."""
        folder = self.target(draft_id)
        state = load(folder)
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
        )

    async def check_online_write(self) -> dict:
        """Wait briefly for human approval. Submit a confirmed preview at most once, never retry an uncertain write."""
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
        if pending.path == "isa/":
            result = self.post(pending.path, pending.body)
            if (
                type(result.get("id")) is not int
                or result.get("level") != pending.body["level"]
            ):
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
        folder = self.target(self.context.checkout)
        state = load(folder)
        if payload(state) != pending.body:
            raise Problem(
                "changed_preview",
                "The proposals changed.",
                "Review the new preview before submitting.",
            )
        for key in pending.body["changes"]:
            verify(folder, state, state["answers"][key])
        revisions = self.post(pending.path, pending.body).get("revisions")
        if not isinstance(revisions, dict) or any(
            type(revisions.get(k)) is not int for k in pending.body["changes"]
        ):
            raise Problem(
                "unknown_result",
                "Save result unclear.",
                "Verify answers online before any retry.",
                user=True,
            )
        for key, change in pending.body["changes"].items():
            state["remote"]["answers"][key] = {
                **change,
                "revision": revisions[key],
                "accepted": False,
                "linked": False,
            }
        write(folder / ".tta.json", json.dumps(state))
        return {
            "saved": len(pending.body["changes"]),
            "review_url": self.context.origin + state["remote"]["review"],
            "next": "Proposals saved, not accepted. Review on the website.",
        }
