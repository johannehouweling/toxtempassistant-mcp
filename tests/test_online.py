"""Online browsing via MCP without credentials in chat or local copies."""

import asyncio
import json
import subprocess
import sys
from unittest.mock import Mock

import httpx
import pytest
from mcp.server.fastmcp.exceptions import ToolError
from toxtempassistant_mcp.server import create_server


def account_response(*, drafts=False, create=False):
    return {
        "api_version": 1,
        "id": 4,
        "permissions": {"read": True, "drafts": drafts, "create": create},
        "workspaces": [],
        "expires_at": "2038-01-01T00:00:00+00:00",
    }


def call(app, tool, **kwargs):
    result = asyncio.run(app.call_tool(tool, kwargs))
    return json.loads(result[0].text)


def online_server():
    app = create_server()
    call(app, "set_working_scope", scope="online")
    return app


def test_setup_timeout():
    config = subprocess.check_output(
        [sys.executable, "-m", "toxtempassistant_mcp", "config"]
    )
    assert json.loads(config)["mcpServers"]["toxtempassistant"]["timeout"] == 300


def test_slow_signin_and_two_network_retries(monkeypatch):
    from toxtempassistant_mcp import online

    window = Mock()
    window.result.side_effect = [None, None, "tta_mcp_example"]
    launch = Mock(return_value=window)
    monkeypatch.setattr(online, "request_grant", launch)
    send = Mock(
        side_effect=[
            httpx.ReadTimeout("slow"),
            httpx.Response(503),
            httpx.Response(200, json=account_response(drafts=False, create=False)),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = online_server()
    assert call(app, "connect_account")["connected"]
    assert launch.call_args.args[1] == "session"
    assert window.result.call_count == 3
    assert launch.call_count == 1 and send.call_count == 3


def test_long_signin_continues_without_chat_confirmation(monkeypatch):
    from toxtempassistant_mcp import online

    monkeypatch.setattr(online, "WAIT_SLICE", 0.03)
    window = Mock(result=Mock(return_value=None))
    launch = Mock(return_value=window)
    monkeypatch.setattr(online, "request_grant", launch)
    send = Mock(
        return_value=httpx.Response(
            200, json=account_response(drafts=False, create=False)
        )
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = online_server()
    waiting = call(app, "connect_account")
    assert waiting["pending"] and not waiting["requires_user"]
    assert waiting["next_tool"] == "get_connection_status"
    assert not send.called
    window.result.side_effect = [None, "tta_mcp_example"]
    assert call(app, waiting["next_tool"])["connected"]
    assert send.call_count == 1 and launch.call_count == 1


def test_cancelling_while_waiting_stops_without_verification(monkeypatch):
    from toxtempassistant_mcp import online

    window = Mock(result=Mock(side_effect=[None, ""]))
    monkeypatch.setattr(online, "request_grant", Mock(return_value=window))
    send = Mock()
    monkeypatch.setattr(httpx.Client, "send", send)
    assert call(online_server(), "connect_account")["cancelled"]
    assert not send.called


def test_local_is_not_online(tmp_path, monkeypatch):
    monkeypatch.delenv("TOXTEMPASSISTANT_ORIGIN", raising=False)
    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    app = online_server()
    with pytest.raises(ToolError, match="out_of_scope"):
        call(app, "list_drafts")
    status = call(app, "get_connection_status")
    assert (
        not status["connected"]
        and status["origin"] == "https://toxtempassistant.vhp4safety.nl"
    )
    with pytest.raises(ToolError, match="connect_account"):
        call(app, "list_assays")
    with pytest.raises(ToolError, match="invalid_arguments"):
        call(app, "connect_account", origin="https://example.com")


def test_disconnect_closes_pending_window(monkeypatch):
    from toxtempassistant_mcp import online

    monkeypatch.setattr(online, "WAIT_SLICE", 0.01)
    window = Mock(result=Mock(return_value=None))
    monkeypatch.setattr(online, "request_grant", lambda origin, storage: window)
    app = online_server()
    assert call(app, "connect_account")["pending"]
    assert not call(app, "disconnect_account")["connected"]
    window.close.assert_called_once()
    assert not call(app, "get_connection_status").get("pending")


def test_remember_verified_grant_until_disconnect_or_revocation(monkeypatch):
    from toxtempassistant_mcp import online

    records = {}

    class Store:
        def get_password(self, service, user):
            return records.get((service, user))

        def set_password(self, service, user, password):
            records[service, user] = password

        def delete_password(self, service, user):
            del records[service, user]

    Store.__module__ = "keyring.backends.SecretService"
    Store.__name__ = "Keyring"
    monkeypatch.setattr("keyring.get_keyring", Store)
    launch = Mock(return_value=Mock(result=Mock(return_value="tta_mcp_example")))
    monkeypatch.setattr(online, "request_grant", launch)
    send = Mock(
        return_value=httpx.Response(
            200, json=account_response(drafts=False, create=False)
        )
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = online_server()
    assert call(app, "connect_account")["remembered"]
    assert launch.call_args.args[1] == "persistent"
    assert len(records) == 1
    resumed = online_server()
    assert call(resumed, "get_connection_status")["connected"]
    assert launch.call_count == 1
    with monkeypatch.context() as m:
        m.setenv("TOXTEMPASSISTANT_ORIGIN", "https://other.example")
        assert not call(online_server(), "get_connection_status")["connected"]
    call(resumed, "disconnect_account")
    assert not records
    assert not call(online_server(), "get_connection_status")["connected"]
    call(resumed, "connect_account")
    key = next(iter(records))
    records[key] = json.dumps(
        {"expires_at": "2000-01-01T00:00:00+00:00", "grant": "tta_mcp_example"}
    )
    assert not call(online_server(), "get_connection_status")["connected"]
    assert not records
    call(online_server(), "connect_account")
    send.return_value = httpx.Response(401)
    with pytest.raises(ToolError, match="grant_expired"):
        call(online_server(), "get_connection_status")
    assert not records


def test_retry_budget_and_no_repeated_login(monkeypatch):
    from toxtempassistant_mcp import online

    launch = Mock(return_value=Mock(result=Mock(return_value="tta_mcp_example")))
    monkeypatch.setattr(online, "request_grant", launch)
    send = Mock(side_effect=httpx.ReadTimeout("slow"))
    monkeypatch.setattr(httpx.Client, "send", send)
    app = online_server()
    with pytest.raises(ToolError, match="online_unreachable"):
        call(app, "connect_account")
    assert send.call_count == 3 and launch.call_count == 1
    send.side_effect = [httpx.Response(401)]
    with pytest.raises(ToolError, match="grant_expired"):
        call(app, "get_connection_status")
    assert send.call_count == 4 and launch.call_count == 1
    assert not call(app, "get_connection_status")["connected"]


def test_browse_then_disconnect(tmp_path, monkeypatch):
    from toxtempassistant_mcp import online

    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    monkeypatch.setattr(
        online,
        "request_grant",
        lambda origin, storage: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    paths = []

    def handle(request):
        paths.append(request.url.path)
        assert request.method == "GET"
        assert request.headers["Authorization"] == "Bearer tta_mcp_example"
        if request.url.path.endswith("/me/"):
            return httpx.Response(200, json=account_response(drafts=True, create=False))
        if request.url.path.endswith("/assays/"):
            return httpx.Response(200, json={"assays": [{"id": 7, "title": "Example"}]})
        assert request.url.path == "/api/preview/mcp/assays/7/"
        return httpx.Response(
            200,
            json={
                "id": 7,
                "title": "Example",
                "review": "/assay/7/",
                "can_draft": True,
                "template": "test",
                "questions": [
                    {"section": "9", "heading": "Overview", "id": "11", "text": "Title?"},
                    {"section": "10", "heading": "Other", "id": "12", "text": "More?"},
                ],
                "answers": {
                    "11": {
                        "text": "Example answer",
                        "accepted": True,
                        "abstained": False,
                    },
                    "12": {"text": "OTHER_SECTION"},
                },
            },
        )

    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(
        httpx.Client,
        "send",
        lambda self, request, **kw: transport.handle_request(request),
    )
    app = online_server()
    status = call(app, "connect_account")
    assert status["connected"] and "tta_mcp_example" not in str(status)
    assert call(app, "get_connection_status")["connected"]
    assert "connect_account" not in call(app, "get_working_context")["available_actions"]
    assert call(app, "list_assays")["assays"][0]["id"] == 7
    outline = call(app, "open_assay", assay_id=7)
    assert outline["review_url"].endswith("/assay/7/") and "Example answer" not in str(
        outline
    )
    details = call(app, "open_assay", assay_id=7, section="9")
    assert "Example answer" in str(details) and "OTHER_SECTION" not in str(details)
    assert not list(tmp_path.rglob(".tta.json"))
    assert not call(app, "disconnect_account")["connected"]
    context = call(app, "get_working_context")
    assert (
        context["scope"] == "online"
        and not context["selection"]
        and "list_assays" not in context["available_actions"]
    )
    before = len(paths)
    assert not call(app, "get_connection_status")["connected"] and len(paths) == before


def test_cancel_expiry_and_service_failure(monkeypatch):
    from toxtempassistant_mcp import online

    values = iter(["", "tta_mcp_example"])
    monkeypatch.setattr(
        online,
        "request_grant",
        lambda origin, storage: Mock(result=Mock(return_value=next(values))),
    )
    responses = iter(
        [
            httpx.Response(200, json=account_response(drafts=False, create=False)),
            httpx.Response(500, text="PRIVATE_ERROR"),
            httpx.Response(401, text="PRIVATE_ERROR"),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", lambda *a, **k: next(responses))
    app = online_server()
    assert call(app, "connect_account")["cancelled"]
    assert not call(app, "get_connection_status")["connected"]
    assert call(app, "connect_account")["connected"]
    for code in ("online_error", "grant_expired"):
        with pytest.raises(ToolError) as caught:
            call(app, "list_assays")
        error = json.loads(str(caught.value))
        assert error["code"] == code and error["requires_user"] and error["next"]
        assert "PRIVATE_ERROR" not in str(error) and "tta_mcp_example" not in str(error)
    assert not call(app, "get_connection_status")["connected"]


def test_unsupported_keyring_is_never_used(monkeypatch):
    from toxtempassistant_mcp import online

    store = Mock()
    monkeypatch.setattr("keyring.get_keyring", lambda: store)
    monkeypatch.setattr(
        online,
        "request_grant",
        lambda origin, storage: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    monkeypatch.setattr(
        httpx.Client,
        "send",
        Mock(
            return_value=httpx.Response(
                200, json=account_response(drafts=False, create=False)
            )
        ),
    )
    status = call(online_server(), "connect_account")
    assert status["connected"] and not status["remembered"]
    assert not call(online_server(), "get_connection_status")["connected"]
    assert not store.method_calls


def test_permissions_and_scope_transitions(monkeypatch):
    from toxtempassistant_mcp import online

    monkeypatch.setattr(
        online,
        "request_grant",
        Mock(return_value=Mock(result=Mock(return_value="tta_mcp_example"))),
    )
    send = Mock(
        side_effect=[
            httpx.Response(200, json=account_response(drafts=False, create=False)),
            httpx.Response(403),
            httpx.Response(404),
            httpx.Response(200, json=account_response(drafts=False, create=False)),
            httpx.Response(401),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = online_server()
    call(app, "connect_account")
    assert "open_assay" in {t.name for t in asyncio.run(app.list_tools())}
    for code in ("access_denied", "assay_unavailable"):
        with pytest.raises(ToolError, match=code):
            call(app, "open_assay", assay_id=7)
        context = call(app, "get_working_context")
        assert context["scope"] == "online" and not context["selection"]
        assert not context["capabilities"]["create_assay"]
    local = call(app, "set_working_scope", scope="local", explicit_switch=True)
    assert "connection" not in local and "open_assay" not in local["available_actions"]
    back = call(app, "set_working_scope", scope="online", explicit_switch=True)
    assert not back["connection"]["verified"]
    assert call(app, "get_connection_status")["connected"]
    with pytest.raises(ToolError, match="grant_expired"):
        call(app, "list_assays")
    context = call(app, "get_working_context")
    assert (
        context["scope"] == "online" and "list_assays" not in context["available_actions"]
    )
    assert all(c.args[0].method == "GET" for c in send.call_args_list)


def test_pending_signin_is_closed_on_switch(monkeypatch):
    from toxtempassistant_mcp import online

    monkeypatch.setattr(online, "WAIT_SLICE", 0)
    window = Mock(result=Mock(return_value=None))
    monkeypatch.setattr(online, "request_grant", Mock(return_value=window))
    app = online_server()
    assert call(app, "connect_account")["pending"]
    assert call(app, "get_working_context")["connection"]["pending"]
    call(app, "set_working_scope", scope="local", explicit_switch=True)
    window.close.assert_called_once()


@pytest.mark.parametrize(
    "version,code",
    [
        (2, "incompatible_api_version"),
        (None, "incompatible_api_version"),
        (True, "incompatible_api_version"),
        (1, "invalid_online_response"),
    ],
)
def test_contract_mismatch_does_not_enable_browsing(monkeypatch, version, code):
    from toxtempassistant_mcp import online

    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    data = {"id": 4, "drafts": True}
    if version is not None:
        data["api_version"] = version
    send = Mock(return_value=httpx.Response(200, json=data))
    monkeypatch.setattr(httpx.Client, "send", send)
    app = online_server()
    with pytest.raises(ToolError, match=code):
        call(app, "connect_account")
    assert "list_assays" not in call(app, "get_working_context")["available_actions"]
    assert send.call_args.args[0].headers["X-TTA-MCP-Version"] == "1"


@pytest.mark.parametrize(
    "version,hint", [(2, "update ToxTempAssistant MCP"), (0, "administrator")]
)
def test_contract_change_withdraws_tools_and_explains_which_side_to_update(
    monkeypatch, version, hint
):
    from toxtempassistant_mcp import online

    monkeypatch.setattr(
        online,
        "request_grant",
        lambda *_: Mock(result=Mock(return_value="tta_mcp_example")),
    )
    send = Mock(
        side_effect=[
            httpx.Response(200, json=account_response(create=True)),
            httpx.Response(
                412, json={"api_version": version, "error": "incompatible_api_version"}
            ),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", send)
    app = online_server()
    call(app, "connect_account")
    with pytest.raises(ToolError, match=hint):
        call(app, "list_assays")
    context = call(app, "get_working_context")
    assert (
        context["scope"] == "online"
        and "create_online_record" not in context["available_actions"]
        and not context["connection"]["verified"]
    )
    assert send.call_count == 2


def test_context_alone_completes_pending_browser_login(monkeypatch):
    from toxtempassistant_mcp import online

    monkeypatch.setattr(online, "WAIT_SLICE", 0)
    window = Mock(result=Mock(return_value=None))
    launch = Mock(return_value=window)
    send = Mock(return_value=httpx.Response(200, json=account_response(create=True)))
    monkeypatch.setattr(online, "request_grant", launch)
    monkeypatch.setattr(httpx.Client, "send", send)
    app = create_server()
    assert call(app, "set_working_scope", scope="online", connect_now=True)["pending"]
    for _ in range(2):
        assert call(app, "get_working_context")["connection"]["pending"]
    assert not send.called
    window.result.return_value = "tta_mcp_example"
    context = call(app, "get_working_context")
    assert context["connection"]["verified"] and not context["connection"]["pending"]
    assert "create_online_record" in context["available_actions"]
    assert call(app, "get_working_context")["connection"]["verified"]
    assert send.call_count == launch.call_count == 1
