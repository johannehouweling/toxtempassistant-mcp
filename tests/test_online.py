"""Online browsing via MCP without credentials in chat or local copies."""

import asyncio
import json

import httpx
import pytest
from mcp.server.fastmcp.exceptions import ToolError
from toxtempassistant_mcp.server import create_server


def call(app, tool, **kwargs):
    result = asyncio.run(app.call_tool(tool, kwargs))
    return json.loads(result[0].text)


def test_local_is_not_online(tmp_path, monkeypatch):
    monkeypatch.delenv("TOXTEMPASSISTANT_ORIGIN", raising=False)
    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    app = create_server()
    local = call(app, "list_drafts")
    assert "list_assays" in local["next"] and local["scope"] == "local"
    status = call(app, "get_connection_status")
    assert (
        not status["connected"]
        and status["origin"] == "https://toxtempassistant.vhp4safety.nl"
    )
    with pytest.raises(ToolError, match="connect_account"):
        call(app, "list_assays")
    with pytest.raises(ToolError, match="invalid_arguments"):
        call(app, "connect_account", origin="https://example.com")


def test_browse_then_disconnect(tmp_path, monkeypatch):
    from toxtempassistant_mcp import online

    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    monkeypatch.setattr(online, "request_grant", lambda origin: "tta_mcp_example")
    paths = []

    def handle(request):
        paths.append(request.url.path)
        assert request.method == "GET"
        assert request.headers["Authorization"] == "Bearer tta_mcp_example"
        if request.url.path.endswith("/me/"):
            return httpx.Response(200, json={"id": 4, "workspaces": [], "drafts": True})
        if request.url.path.endswith("/assays/"):
            return httpx.Response(200, json={"assays": [{"id": 7, "title": "Example"}]})
        assert request.url.path == "/api/preview/mcp/assays/7/"
        return httpx.Response(
            200,
            json={
                "id": 7,
                "title": "Example",
                "review": "/assay/7/",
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
    app = create_server()
    status = call(app, "connect_account")
    assert status["connected"] and "tta_mcp_example" not in str(status)
    assert call(app, "get_connection_status")["connected"]
    assert call(app, "list_assays")["assays"][0]["id"] == 7
    outline = call(app, "open_assay", assay_id=7)
    assert outline["review_url"].endswith("/assay/7/") and "Example answer" not in str(
        outline
    )
    details = call(app, "open_assay", assay_id=7, section="9")
    assert "Example answer" in str(details) and "OTHER_SECTION" not in str(details)
    assert not list(tmp_path.rglob(".tta.json"))
    assert not call(app, "disconnect_account")["connected"]
    before = len(paths)
    assert not call(app, "get_connection_status")["connected"] and len(paths) == before


def test_cancel_expiry_and_service_failure(monkeypatch):
    from toxtempassistant_mcp import online

    values = iter(["", "tta_mcp_example"])
    monkeypatch.setattr(online, "request_grant", lambda origin: next(values))
    responses = iter(
        [
            httpx.Response(200, json={"id": 4}),
            httpx.Response(500, text="PRIVATE_ERROR"),
            httpx.Response(401, text="PRIVATE_ERROR"),
        ]
    )
    monkeypatch.setattr(httpx.Client, "send", lambda *a, **k: next(responses))
    app = create_server()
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
