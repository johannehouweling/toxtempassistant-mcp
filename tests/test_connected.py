"""Test the desktop workflow at the HTTP boundary, without Django."""

import asyncio
import json

import httpx
from toxtempassistant_mcp import connected
from toxtempassistant_mcp.server import create_server


def account_response(*, drafts=False, create=False):
    return {
        "api_version": 1,
        "id": 42,
        "permissions": {"read": True, "drafts": drafts, "create": create},
        "workspaces": [],
        "expires_at": "2038-01-01T00:00:00+00:00",
    }


def test_checkout_cancel_then_confirm(tmp_path, monkeypatch):
    origin = "https://testserver"
    sent = []

    def route(request):
        match request.method, request.url.path:
            case "GET", "/api/preview/mcp/me/":
                return httpx.Response(
                    200, json=account_response(drafts=True, create=False)
                )
            case "GET", "/api/preview/mcp/assays/9/":
                return httpx.Response(
                    200,
                    json={
                        "id": 9,
                        "title": "Example",
                        "template": "abc",
                        "review": "/review/9/",
                        "can_draft": True,
                        "questions": [
                            {
                                "id": "5",
                                "section": "1",
                                "heading": "Overview",
                                "text": "Title?",
                            }
                        ],
                        "answers": {},
                    },
                )
            case "POST", "/api/preview/mcp/assays/9/sync/":
                sent.append(json.loads(request.content))
                return httpx.Response(200, json={"revisions": {"5": 2}})
            case _:
                raise AssertionError(request.url)

    monkeypatch.setattr(
        connected,
        "client",
        lambda url: httpx.Client(
            transport=httpx.MockTransport(route), base_url=url + "/api/preview/mcp/"
        ),
    )
    quote = "Private internal notes are not transmitted."
    (tmp_path / "private.txt").write_text(quote)
    connected.checkout(tmp_path, origin, 9, ["private.txt"])
    server = create_server(tmp_path)
    asyncio.run(
        server.call_tool(
            "save_answer",
            {
                "question": "5",
                "text": "New title",
                "source": "private.txt",
                "quote": quote,
            },
        )
    )
    monkeypatch.setattr("builtins.input", lambda _: "cancel")
    connected.sync(tmp_path, origin)
    assert not sent
    monkeypatch.setattr("builtins.input", lambda _: "SEND")
    connected.sync(tmp_path, origin)
    connected.sync(tmp_path, origin)
    assert sent == [
        {
            "template": "abc",
            "changes": {"5": {"revision": None, "text": "New title", "abstained": False}},
        }
    ]
