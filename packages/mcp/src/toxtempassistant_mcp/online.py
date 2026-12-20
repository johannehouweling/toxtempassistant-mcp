"""Read live online records without implicitly creating a local working copy."""

import asyncio
import os
import re
import time
from collections.abc import Awaitable, Callable

import httpx
from toxtempassistant_core.problems import Problem

from .authoring import Authoring
from .connected import api_client, validate_origin
from .contract import check_response, validate_account
from .recovery import DesktopServer
from .signin import SignIn, request_grant
from .vault import Vault

DEFAULT_ORIGIN = "https://toxtempassistant.vhp4safety.nl"
# Reserve time for the browser launch and verification on 60-second clients.
WAIT_SLICE = 20.0
POLL_INTERVAL = 0.25
CONNECT = "Ask whether to call connect_account. Use the local browser tab, never ask for credentials in chat."


def register_online(
    server: DesktopServer,
) -> tuple[
    Authoring,
    Callable[[], None],
    Callable[[], Awaitable[dict]],
    Callable[[], Awaitable[dict]],
]:
    """Restore only this site's authorized grant on the first online request."""
    origin = str(
        validate_origin(os.environ.get("TOXTEMPASSISTANT_ORIGIN", DEFAULT_ORIGIN))
    ).rstrip("/")
    server.working.origin = origin
    grant = ""
    vault = Vault(origin)
    pending: SignIn | None = None

    def finish_signin() -> dict | None:
        nonlocal pending, grant
        if not grant and pending is None:
            grant = vault.restore()
        if pending is None:
            return None
        try:
            value = pending.result()
        except Problem:
            pending = None
            server.working.signin_pending = False
            raise
        if value is None:
            return {
                "connected": False,
                "pending": True,
                "requires_user": False,
                "next_tool": "get_connection_status",
                "storage": vault.storage,
                "next": "The browser is still waiting for sign-in. Call get_connection_status now, without waiting for a chat reply. Each call waits locally. Repeat only while pending=true. Never ask for credentials or reopen the tab.",
            }
        pending = None
        server.working.signin_pending = False
        if not value:
            return {
                "connected": False,
                "cancelled": True,
                "next": "Stop. Do not reopen the tab unless the researcher asks.",
            }
        if not re.fullmatch(r"tta_mcp_[A-Za-z0-9_-]{1,120}", value):
            raise Problem(
                "invalid_grant", "Not a personal desktop grant.", CONNECT, user=True
            )
        grant = value
        return None

    def fetch(path: str, body: dict | None = None) -> dict:
        nonlocal grant
        if not grant:
            result = finish_signin()
            if result:
                raise Problem(
                    "signin_pending" if result.get("pending") else "signin_cancelled",
                    "Sign-in is not complete.",
                    result["next"],
                    user=True,
                )
        if not grant:
            raise Problem(
                "not_connected",
                "This desktop assistant is not connected to the online account. Browser login is separate.",
                CONNECT,
                user=True,
            )
        try:
            with api_client(origin, grant) as api:
                for attempt in range(3 if body is None else 1):
                    if attempt:
                        time.sleep(0.5 * attempt)
                    try:
                        if body is not None:
                            response = api.post(path, json=body, timeout=20)
                            break
                        response = api.get(path, timeout=10)
                    except (httpx.TimeoutException, httpx.NetworkError):
                        if body is not None or attempt == 2:
                            raise
                        continue
                    if (
                        response.status_code not in {502, 503, 504}
                        or "retry-after" in response.headers
                    ):
                        break
        except httpx.HTTPError as exc:
            if body is not None:
                raise Problem(
                    "unknown_result",
                    "The write result is uncertain.",
                    "Verify the record on the website. Never repeat a write automatically.",
                    user=True,
                ) from exc
            raise Problem(
                "online_unreachable",
                "Could not reach the online service.",
                "Stop automatic retries. Ask the researcher to check the network before trying again. Do not report an empty account.",
                user=True,
            ) from exc
        if response.status_code == 429 and path == "isa/" and body is not None:
            try:
                data = response.json()
            except ValueError:
                data = None
            level = data.get("level") if isinstance(data, dict) else None
            limit = data.get("limit") if isinstance(data, dict) else None
            if (
                level not in ("investigation", "study", "assay")
                or type(limit) is not int
                or limit < 0
            ):
                raise Problem(
                    "creation_limit",
                    "Online creation was rate limited.",
                    "Stop automatic retries. Contact the ToxTempAssistant maintainer for help.",
                    user=True,
                )
            delay = response.headers.get("Retry-After", "")
            wait = (
                f"Wait at least {delay} seconds before requesting creation again. "
                if delay.isdecimal() and limit
                else ""
            )
            raise Problem(
                "creation_limit",
                f"MCP {level} creation limit: {limit} per hour. No records created.",
                wait
                + "Do not retry automatically. Contact the ToxTempAssistant maintainer if you need a higher limit.",
                user=True,
            )
        if response.status_code == 412:
            author.reset()
            server.working.account.clear()
            server.working.selection.clear()
            check_response(response)
        if body is not None and response.status_code in (400, 409):
            raise Problem(
                "write_conflict",
                "Record rejected or changed; no changes applied.",
                "Check for duplicate titles, invalid fields, protected answers or changed revisions. Review online before starting a fresh proposal.",
                user=True,
            )
        if response.status_code == 401:
            author.reset()
            server.working.account.clear()
            server.working.selection.clear()
            vault.forget(grant)
            grant = ""
            raise Problem(
                "grant_expired",
                "The personal grant expired, was revoked or was not accepted.",
                CONNECT,
                user=True,
            )
        if response.status_code in (403, 404):
            author.reset()
            server.working.selection.clear()
        if response.status_code == 403:
            if path == "me/":
                server.working.account.clear()
            raise Problem(
                "access_denied",
                "Online access was denied.",
                "Ask the researcher to verify account and workspace permissions on the website.",
                user=True,
            )
        if (
            response.status_code == 404
            and path.startswith("assays/")
            and path != "assays/"
        ):
            raise Problem(
                "assay_unavailable",
                "That assay no longer exists or is not accessible.",
                "Refresh list_assays and use an ID shown there, not a local draft ID.",
            )
        if body is not None and not response.is_success:
            raise Problem(
                "unknown_result",
                "The server did not confirm the write.",
                "Check the website before any retry. Do not submit automatically.",
                user=True,
            )
        if not response.is_success:
            raise Problem(
                "online_error",
                f"The online service returned HTTP {response.status_code}.",
                "Stop and ask the researcher to check the service. Do not substitute local records or retry login repeatedly.",
                user=True,
            )
        try:
            result = response.json()
        except ValueError:
            result = None
        if not isinstance(result, dict):
            raise bad_response()
        return result

    def bad_response() -> Problem:
        return Problem(
            "invalid_online_response",
            "The server did not return the expected ToxTempAssistant data.",
            "Ask the researcher to check the configured site and preview API version before retrying.",
            user=True,
        )

    async def wait_for_status(deadline: float) -> dict:
        # Only poll the local helper. Do not contact the website until it finishes.
        window = pending
        waiting = finish_signin()
        while waiting and waiting.get("pending"):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return waiting
            await asyncio.sleep(min(POLL_INTERVAL, remaining))
            if pending is not window:
                if not grant:
                    return {
                        "connected": False,
                        "cancelled": True,
                        "next": "Sign-in stopped. Do not reopen the tab.",
                    }
                if server.working.account:
                    return {"connected": True, "next": server.working.describe()["next"]}
                waiting = None
                break
            waiting = finish_signin()
        if waiting:
            return waiting
        if not grant:
            return {
                "connected": False,
                "origin": origin,
                "storage": vault.storage,
                "next_tool": "connect_account",
                "requires_user": True,
                "next": f"If the researcher requested connection, call connect_account now. Otherwise ask to open sign-in for {origin.removeprefix('https://')}. Do not request documents, send a website link or ask for credentials.",
            }
        try:
            me = validate_account(fetch("me/"))
        except Problem as error:
            if error.code in ("incompatible_api_version", "invalid_online_response"):
                author.reset()
                server.working.account.clear()
                server.working.selection.clear()
            raise
        rights = me["permissions"]
        if not vault.remembered:
            vault.save(grant, me["expires_at"])
        if server.working.account.get("account_id") != me["id"] or any(
            server.working.account.get(k) and not rights[k] for k in ("create", "drafts")
        ):
            author.reset()
            server.working.selection.clear()
        server.working.account = {
            "create": rights["create"],
            "drafts": rights["drafts"],
            "account_id": me["id"],
            "remembered": vault.remembered,
            "expires_at": me.get("expires_at"),
        }
        return {
            "scope": "online",
            "connected": True,
            "origin": origin,
            "account_id": me["id"],
            "remembered": vault.remembered,
            "expires_at": me.get("expires_at"),
            "capabilities": server.working.describe()["capabilities"],
            "access": "Online authoring"
            if server.working.account["drafts"] or server.working.account["create"]
            else "read-only MCP",
            "next": (
                ""
                if vault.remembered
                else "Tell the researcher this connection is not saved and will end when MCP stops. "
            )
            + server.working.describe()["next"],
        }

    @server.tool()
    async def get_connection_status() -> dict:
        """Check online access. While pending, call again without asking for chat confirmation."""
        return await wait_for_status(time.monotonic() + WAIT_SLICE)

    @server.tool()
    async def connect_account() -> dict:
        """Open sign-in once with consent. Follow pending with get_connection_status, not a chat question."""
        nonlocal pending, grant
        deadline = time.monotonic() + WAIT_SLICE
        if not grant and pending is None:
            grant = vault.restore()
        if not grant and pending is None:
            pending = request_grant(origin, vault.storage)
            server.working.signin_pending = True
        return await wait_for_status(deadline)

    @server.tool()
    async def change_online_access() -> dict:
        """With consent reconnect to choose creation and/or draft rights on the website. Replacing access affects other clients."""
        disconnect_account()
        return await connect_account()

    def cancel_pending() -> None:
        nonlocal pending
        if pending is not None:
            pending.close()
            pending = None
        server.working.signin_pending = False

    @server.tool()
    def disconnect_account() -> dict:
        """Forget the desktop connection. Does not log out the browser or revoke the grant."""
        nonlocal grant
        cancel_pending()
        author.reset()
        grant = ""
        server.working.account.clear()
        server.working.selection.clear()
        removed = vault.forget()
        return {
            "connected": False,
            "next": (
                "Saved access cleared. "
                if removed
                else "This process disconnected. Could not verify removal from the OS store. "
            )
            + f"To revoke access on all clients use {origin}/account/mcp/.",
        }

    @server.tool()
    def list_assays(offset: int = 0) -> dict:
        """List my online ToxTemps, including shared assays, not local drafts. Returns up to 25 titles."""
        if offset < 0:
            raise Problem(
                "invalid_offset",
                "Offset cannot be negative.",
                "Start at 0 and follow next_offset.",
            )
        rows = fetch("assays/").get("assays")
        if not isinstance(rows, list) or not all(
            isinstance(r, dict)
            and type(r.get("id")) is int
            and isinstance(r.get("title"), str)
            for r in rows
        ):
            raise bad_response()
        return {
            "scope": "online",
            "total": len(rows),
            "assays": [
                {"id": r["id"], "title": r["title"]} for r in rows[offset : offset + 25]
            ],
            "next_offset": offset + 25 if offset + 25 < len(rows) else None,
            "next": "Use open_assay with the selected numeric id."
            if rows
            else "No accessible assays with a questionnaire were returned. Check the account and workspace memberships.",
        }

    @server.tool()
    def open_assay(assay_id: int, section: str = "") -> dict:
        """Read an online ToxTemp live. Omit section for its outline and web edit link. Never writes or saves a local copy."""
        if assay_id <= 0:
            raise Problem(
                "invalid_assay_id",
                "Expected a positive assay ID.",
                "Use a numeric id returned by list_assays.",
            )
        data = fetch(f"assays/{assay_id}/")
        questions = data.get("questions")
        answers = data.get("answers")
        review = data.get("review")
        if (
            type(data.get("can_draft")) is not bool
            or not isinstance(data.get("template"), str)
            or data.get("id") != assay_id
            or not isinstance(data.get("title"), str)
            or not isinstance(review, str)
            or not review.startswith("/")
            or review.startswith("//")
            or not isinstance(questions, list)
            or not isinstance(answers, dict)
            or not all(
                isinstance(q, dict)
                and all(
                    isinstance(q.get(k), str)
                    for k in ("id", "section", "heading", "text")
                )
                for q in questions
            )
        ):
            raise bad_response()
        info = {
            "scope": "online",
            "id": assay_id,
            "title": data["title"],
            "review_url": origin + review,
        }
        if section and section not in {q["section"] for q in questions}:
            raise Problem(
                "unknown_section",
                "Unknown online section ID.",
                "Call open_assay without section and use an exact section key.",
            )
        server.working.editable = (
            server.working.account.get("drafts") is True and data.get("can_draft") is True
        )
        info["can_draft"] = server.working.editable
        sections = {q["section"]: q["heading"] for q in questions}
        if not section:
            server.working.selection = {"assay_id": assay_id}
            return {
                **info,
                "sections": sections,
                "total": len(questions),
                "next": "Use prepare_online_assay to draft from documents or open_assay for sections."
                if server.working.editable
                else "Use open_assay for sections. Check draft access and website permissions before editing.",
            }
        items = []
        for question in questions:
            if question["section"] == section:
                answer = answers.get(question["id"], {})
                if not isinstance(answer, dict):
                    raise bad_response()
                items.append(
                    {
                        "id": question["id"],
                        "question": question["text"],
                        "answer": answer.get("text"),
                        "accepted": answer.get("accepted", False),
                        "abstained": answer.get("abstained", False),
                    }
                )
        server.working.selection = {"assay_id": assay_id, "section": section}
        return {**info, "questions": items}

    author = Authoring(server, fetch, fetch)
    return author, cancel_pending, connect_account, get_connection_status
