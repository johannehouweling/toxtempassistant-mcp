import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_stdio_working_scope(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "toxtempassistant_mcp", "--dynamic-tools"],
        env={
            **os.environ,
            "TOXTEMPASSISTANT_HOME": str(tmp_path),
            "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
        },
    )

    async def exercise():
        notifications = []

        async def receive(message):
            if (
                getattr(getattr(message, "root", None), "method", None)
                == "notifications/tools/list_changed"
            ):
                notifications.append(message)

        async with (
            stdio_client(params) as streams,
            ClientSession(*streams, message_handler=receive) as session,
        ):
            init = await session.initialize()
            assert init.capabilities.tools.listChanged

            async def names():
                return {t.name for t in (await session.list_tools()).tools}

            async def call(name, **kwargs):
                response = await session.call_tool(name, kwargs)
                assert not response.isError, response.content
                return json.loads(response.content[0].text)

            controls = {"get_working_context", "set_working_scope"}
            assert await names() == controls
            assert (await call("get_working_context"))["scope"] == "undecided"
            assert (await session.call_tool("list_drafts", {})).isError
            await call("set_working_scope", scope="online")
            assert await names() == controls | {
                "get_connection_status",
                "connect_account",
                "disconnect_account",
            }
            stale = await session.call_tool("open_draft", {"draft_id": "private"})
            assert (
                stale.isError
                and json.loads(stale.content[0].text)["code"] == "out_of_scope"
            )
            assert not (tmp_path / "drafts").exists()
            assert not (await call("get_connection_status"))["connected"]
            await call("disconnect_account")
            assert (await call("get_working_context"))["scope"] == "online"
            assert (
                await session.call_tool("set_working_scope", {"scope": "local"})
            ).isError
            assert (await call("get_working_context"))["scope"] == "online"
            await call("set_working_scope", scope="local", explicit_switch=True)
            assert "start_draft" in await names() and "list_assays" not in await names()
            assert (await session.call_tool("connect_account", {})).isError
            assert (await call("list_drafts"))["scope"] == "local"
            assert len(notifications) == 2

    asyncio.run(exercise())


def test_cached_host_still_enforces_scope():
    import pytest
    from mcp.server.fastmcp.exceptions import ToolError
    from toxtempassistant_mcp.server import create_server

    app = create_server(static_tools=True)
    names = {t.name for t in asyncio.run(app.list_tools())}
    assert {"start_draft", "list_assays"} <= names
    asyncio.run(app.call_tool("set_working_scope", {"scope": "online"}))
    with pytest.raises(ToolError, match="out_of_scope"):
        asyncio.run(app.call_tool("start_draft", {"title": "Not permitted"}))
    assert names == {t.name for t in asyncio.run(app.list_tools())}


def test_any_host_can_keep_initial_catalog(tmp_path):
    from mcp.types import Implementation

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "toxtempassistant_mcp"],
        env={
            **os.environ,
            "TOXTEMPASSISTANT_HOME": str(tmp_path),
            "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
            "TOXTEMPASSISTANT_ORIGIN": "https://research.example:8443",
        },
    )

    async def run():
        async with (
            stdio_client(params) as streams,
            ClientSession(
                *streams, client_info=Implementation(name="generic-desktop", version="1")
            ) as session,
        ):
            await session.initialize()
            initial = {t.name for t in (await session.list_tools()).tools}
            assert {
                "connect_account",
                "get_connection_status",
                "list_online_isa",
                "create_online_record",
            } <= initial

            async def call(tool, **kwargs):
                result = await session.call_tool(tool, kwargs)
                assert not result.isError
                return json.loads(result.content[0].text)

            context = await call("get_working_context")
            assert context["choices"]["online"] == "Connect to research.example:8443"
            assert context["choices"]["local"] == "On this computer"
            chosen = await call("set_working_scope", scope="online")
            assert (
                chosen["next_tool"] == "get_connection_status"
                and "creation_url" not in chosen
            )
            status = await call(chosen["next_tool"])
            assert status["next_tool"] == "connect_account" and status["requires_user"]
            assert (await session.call_tool("list_drafts", {})).isError

    asyncio.run(run())


def test_explicit_connect_choice_opens_once(monkeypatch):
    from unittest.mock import Mock

    from toxtempassistant_mcp import online, server

    monkeypatch.setattr(online, "WAIT_SLICE", 0)
    launch = Mock(return_value=Mock(result=Mock(return_value=None)))
    monkeypatch.setattr(online, "request_grant", launch)
    app = server.create_server()

    def call(tool, **args):
        return json.loads(asyncio.run(app.call_tool(tool, args))[0].text)

    assert call("get_working_context")["choices"]["online"].startswith("Connect to ")
    assert not launch.called
    for _ in range(2):
        result = call("set_working_scope", scope="online", connect_now=True)
        assert (
            result["scope"] == "online"
            and result["pending"]
            and result["next_tool"] == "get_working_context"
        )
    assert launch.call_count == 1
