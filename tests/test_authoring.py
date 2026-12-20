import asyncio
import json
import time
from unittest.mock import Mock

import httpx
import pytest
from mcp.server.fastmcp.exceptions import ToolError
from toxtempassistant_mcp import online, reviewer, server


def account_response(*, drafts=False, create=False):
    return {
        "api_version": 1,
        "id": 1,
        "permissions": {"read": True, "drafts": drafts, "create": create},
        "workspaces": [],
        "expires_at": "2038-01-01T00:00:00+00:00",
    }


def test_authoring_requires_human_confirmation(tmp_path, monkeypatch):
    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    posts = []
    prompts = []

    def launch(url):
        base, key = url.split("/#")
        with httpx.Client(
            base_url=base,
            trust_env=False,
            headers={"Origin": base, "X-Review": key},
            transport=original_transport(),
        ) as client:
            prompts.append(client.post("/review", json={"action": "show"}).json())
            assert client.post(
                "/review",
                json={"action": "accept" if len(prompts) > 1 else "close", "index": 0},
            ).json()["done"]
        return True

    original_transport = httpx.HTTPTransport
    monkeypatch.setattr(reviewer, "launch_browser", launch)

    def handle(request):
        if request.method == "POST":
            posts.append(json.loads(request.content))
            if request.url.path.endswith("sync/"):
                return httpx.Response(200, json={"revisions": {"1": 23}})
            return httpx.Response(
                201, json={"id": 7, "title": "Example", "level": "assay"}
            )
        if request.url.path.endswith("me/"):
            data = account_response(drafts=True, create=True)
            if request.url.params.get("approval") == "1":
                data["author_email"] = "researcher@example.org"
            return httpx.Response(200, json=data)
        if request.url.path.endswith("isa/"):
            return httpx.Response(
                200,
                json={
                    "investigations": [],
                    "assays": [],
                    "studies": [
                        {
                            "id": 2,
                            "title": "Pilot",
                            "can_create": True,
                            "investigation_id": 1,
                        }
                    ],
                    "questionnaires": [{"id": 4, "title": "v1"}],
                },
            )
        return httpx.Response(
            200,
            json={
                "id": 7,
                "title": "Example",
                "review": "/assay/7/",
                "can_draft": True,
                "questions": [
                    {"id": "1", "text": "Title?", "section": "1", "heading": "Title"}
                ],
                "answers": {},
                "template": "snapshot",
            },
        )

    monkeypatch.setattr(
        online,
        "api_client",
        lambda *_: httpx.Client(
            base_url="https://example.org/", transport=httpx.MockTransport(handle)
        ),
    )
    app = server.create_server()

    def call(tool, **args):
        return json.loads(asyncio.run(app.call_tool(tool, args))[0].text)

    call("set_working_scope", scope="online")
    call("connect_account")
    assert call("list_online_isa")["studies"][0]["can_create"]
    args = {
        "level": "assay",
        "parent_id": 2,
        "title": "Example",
        "description": "Synthetic",
        "question_set_id": 4,
    }
    assert call("create_online_record", **args)["staged"] and not prompts
    assert call("review_online_creation")["pending"] and not posts
    assert call("check_online_write")["cancelled"] and not posts
    call("review_online_creation")
    assert call("check_online_write")["id"] == 7
    assert posts == [args]
    assert prompts[-1]["author_email"] == "researcher@example.org"
    assert "researcher@example.org" not in str(call("get_working_context"))
    with pytest.raises(ToolError):
        call("check_online_write")
    call("open_assay", assay_id=7)
    draft = call("prepare_online_assay", assay_id=7)["draft_id"]
    note = tmp_path / "private.txt"
    note.write_text("The synthetic example is documented here.")
    monkeypatch.setattr(server, "pick", lambda *_: [note])
    call("select_sources", draft_id=draft)
    call(
        "save_answer",
        draft_id=draft,
        question="1",
        text="Example",
        source=note.name,
        quote=note.read_text(),
    )
    call("set_working_scope", scope="local", explicit_switch=True)
    assert not call("list_drafts")["drafts"]
    call("set_working_scope", scope="online", explicit_switch=True)
    call("get_connection_status")
    call("open_assay", assay_id=7)
    assert call("list_online_sessions")["sessions"][0]["session_id"] == draft
    assert (
        call("prepare_online_assay", assay_id=7, resume_session=draft)["draft_id"]
        == draft
    )
    call("submit_online_answers", draft_id=draft)
    assert prompts[-1]["author_email"] == "researcher@example.org"
    assert prompts[-1]["comparison"][0]["quote"] == note.read_text()
    assert note.name not in prompts[-1]["text"]
    for _ in range(100):
        if len(posts) == 2:
            break
        time.sleep(0.02)
    assert len(posts) == 2  # no host poll drives the upload
    assert call("check_online_write")["saved"] == 1
    assert posts[1].pop("session_uuid") == draft
    assert posts[1].pop("sync_uuid")
    assert call("get_working_context")["synchronisation"]["synced"] == 1
    assert posts[1] == {
        "template": "snapshot",
        "changes": {"1": {"revision": None, "text": "Example", "abstained": False}},
    }
    assert not list((tmp_path / "drafts").glob("*"))
    call("pause_online_work", draft_id=draft)
    call("open_assay", assay_id=7)
    call("prepare_online_assay", assay_id=7, resume_session=draft)
    assert call("discard_online_work", draft_id=draft)["pending"]
    assert (tmp_path / "sessions" / draft).exists()
    assert call("check_online_write")["discarded"]
    assert not (tmp_path / "sessions" / draft).exists()
    assert len(posts) == 2


@pytest.mark.parametrize(
    "response,code",
    [
        (409, "write_conflict"),
        (503, "unknown_result"),
        (403, "access_denied"),
        (401, "grant_expired"),
    ],
)
def test_confirmed_write_never_retried(monkeypatch, response, code):
    from concurrent.futures import Future

    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    decision = Future()
    decision.set_result(True)
    monkeypatch.setattr(reviewer, "confirm_write", lambda *_: decision)
    send = Mock(
        side_effect=[
            httpx.Response(200, json=account_response(drafts=False, create=True)),
            httpx.Response(
                200,
                json={
                    "investigations": [],
                    "assays": [],
                    "studies": [],
                    "questionnaires": [],
                },
            ),
            httpx.Response(
                200,
                json={
                    **account_response(create=True),
                    "author_email": "researcher@example.org",
                },
            ),
            httpx.Response(response),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = server.create_server()

    def call(tool, **args):
        return json.loads(asyncio.run(app.call_tool(tool, args))[0].text)

    call("set_working_scope", scope="online")
    call("connect_account")
    call("create_online_record", level="investigation", title="Test")
    call("review_online_creation")
    with pytest.raises(ToolError, match=code):
        call("check_online_write")
    with pytest.raises(ToolError):
        call("check_online_write")
    assert send.call_count == 4


def test_read_only_cannot_create_or_stage(monkeypatch):
    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    send = Mock(
        return_value=httpx.Response(
            200, json=account_response(drafts=False, create=False)
        )
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = server.create_server(static_tools=True)

    def call(tool, **args):
        return json.loads(asyncio.run(app.call_tool(tool, args))[0].text)

    call("set_working_scope", scope="online")
    call("connect_account")
    assert "change_online_access" in call("get_working_context")["available_actions"]
    for tool in (
        "create_online_record",
        "prepare_online_assay",
        "save_answer",
        "submit_online_answers",
    ):
        with pytest.raises(ToolError, match="out_of_scope"):
            call(tool)
    assert send.call_count == 1


@pytest.mark.parametrize("identity", [{}, {"author_email": "other@example.org", "id": 2}])
def test_no_approval_for_unknown_or_changed_author(monkeypatch, identity):
    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    confirm = Mock()
    monkeypatch.setattr(reviewer, "confirm_write", confirm)
    me = account_response(create=True)
    send = Mock(
        side_effect=[
            httpx.Response(200, json=me),
            httpx.Response(
                200,
                json={
                    "investigations": [],
                    "studies": [],
                    "assays": [],
                    "questionnaires": [],
                },
            ),
            httpx.Response(200, json={**me, **identity}),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = server.create_server()
    asyncio.run(
        app.call_tool("set_working_scope", {"scope": "online", "connect_now": True})
    )
    asyncio.run(
        app.call_tool("create_online_record", {"level": "investigation", "title": "Test"})
    )
    with pytest.raises(ToolError, match="unverified_author"):
        asyncio.run(app.call_tool("review_online_creation", {}))
    assert not confirm.called and all(
        c.args[0].method == "GET" for c in send.call_args_list
    )


def test_batch_stays_local_until_one_approval(monkeypatch):
    from concurrent.futures import Future

    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    decisions = [Future(), Future()]
    preview = Mock(side_effect=decisions)
    monkeypatch.setattr(reviewer, "confirm_write", preview)
    posts = []

    def handle(request):
        if request.method == "POST":
            posts.append(json.loads(request.content))
            return httpx.Response(
                201,
                json={
                    "id": 7,
                    "level": "assay",
                    "title": "Example",
                    "created_ids": {"investigation": 1, "study": 2, "assay": 7},
                },
            )
        if request.url.path.endswith("me/"):
            return httpx.Response(
                200,
                json={
                    **account_response(create=True),
                    "author_email": "author@example.org",
                },
            )
        return httpx.Response(
            200,
            json={
                "investigations": [],
                "studies": [],
                "assays": [],
                "questionnaires": [{"id": 4, "title": "v1"}],
            },
        )

    monkeypatch.setattr(
        online,
        "api_client",
        lambda *_: httpx.Client(
            base_url="https://example.org/", transport=httpx.MockTransport(handle)
        ),
    )
    app = server.create_server()

    def call(tool, **args):
        return json.loads(asyncio.run(app.call_tool(tool, args))[0].text)

    call("set_working_scope", scope="online", connect_now=True)
    args = {
        "level": "assay",
        "title": "Example",
        "new_investigation": "Project",
        "new_study": "Pilot",
        "description": "Synthetic",
        "question_set_id": 4,
    }
    assert call("create_online_record", **args)["staged"]
    assert not preview.called and not posts
    assert call("get_working_context")["scope"] == "online"
    assert call("review_online_creation")["pending"]
    assert json.loads(preview.call_args.args[2]) == args
    decisions[0].set_result(False)
    assert call("check_online_write")["cancelled"] and not posts
    assert call("review_online_creation")["pending"]
    decisions[1].set_result(True)
    assert call("check_online_write")["created_ids"]["assay"] == 7
    assert posts == [args] and preview.call_count == 2
    assert (
        "review_online_creation" not in call("get_working_context")["available_actions"]
    )


def test_direct_creation_limit_does_not_retry_or_open_dialog(monkeypatch):
    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    preview = Mock()
    monkeypatch.setattr(reviewer, "confirm_write", preview)
    send = Mock(
        side_effect=[
            httpx.Response(200, json=account_response(create=True)),
            httpx.Response(
                200,
                json={
                    "investigations": [],
                    "studies": [],
                    "assays": [],
                    "questionnaires": [],
                },
            ),
            httpx.Response(
                429,
                json={"level": "investigation", "limit": 2},
                headers={"Retry-After": "120"},
            ),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = server.create_server()
    asyncio.run(
        app.call_tool("set_working_scope", {"scope": "online", "connect_now": True})
    )
    with pytest.raises(ToolError) as exc:
        asyncio.run(
            app.call_tool(
                "create_online_record",
                {"level": "investigation", "title": "Project", "create_now": True},
            )
        )
    error = json.loads(str(exc.value))
    assert (
        error["code"] == "creation_limit"
        and "maintainer" in error["next"]
        and "120" in error["next"]
    )
    assert not preview.called and send.call_count == 3
