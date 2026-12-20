"""Verify the actual isError response delivered to a tool-using model."""

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_every_tool_has_recovery_over_stdio(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "toxtempassistant_mcp", "--dynamic-tools"],
        env={**os.environ, "TOXTEMPASSISTANT_HOME": str(tmp_path)},
    )

    async def exercise():
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()

            async def failure(name, args, code):
                result = await session.call_tool(name, args)
                assert result.isError
                message = result.content[0].text
                assert "PRIVATE_VALUE" not in message
                error = json.loads(message)
                assert error["tool"] == name and error["code"] == code
                assert error["message"] and error["next"]
                assert isinstance(error["requires_user"], bool)
                return error

            await session.call_tool("set_working_scope", {"scope": "online"})
            tools = (await session.list_tools()).tools
            for tool in tools:
                assert tool.inputSchema["additionalProperties"] is False
                await failure(
                    tool.name, {"bad_field": "PRIVATE_VALUE"}, "invalid_arguments"
                )
            await session.call_tool(
                "set_working_scope", {"scope": "local", "explicit_switch": True}
            )
            for tool in (await session.list_tools()).tools:
                await failure(
                    tool.name, {"bad_field": "PRIVATE_VALUE"}, "invalid_arguments"
                )
            await failure("unknown", {}, "unknown_tool")
            await failure("start_draft", {"title": "  "}, "invalid_title")
            await failure("open_draft", {"draft_id": "../PRIVATE_VALUE"}, "unknown_draft")
            assert (
                "name" in (await failure("read_source", {}, "invalid_arguments"))["next"]
            )
            await failure("start_draft", {"title": "Example"}, "missing_isa")
            await failure(
                "start_draft",
                {"title": "Example", "study_id": "missing"},
                "unknown_parent",
            )
            response = await session.call_tool(
                "start_draft", {"title": "Example", "investigation": "I", "study": "S"}
            )
            created = json.loads(response.content[0].text)
            await failure(
                "start_draft",
                {
                    "title": "Conflict",
                    "study_id": created["isa"]["study"]["id"],
                    "investigation": "Other",
                },
                "missing_isa",
            )
            listing = await session.call_tool("list_drafts", {})
            assert json.loads(listing.content[0].text)["drafts"] == [created]
            draft = created["draft_id"]
            args = {"draft_id": draft}
            await failure(
                "get_template", {**args, "section": "unknown"}, "unknown_section"
            )
            await failure(
                "read_source", {**args, "name": "PRIVATE_VALUE"}, "unknown_source"
            )
            await failure(
                "read_source", {**args, "name": "x", "offset": -1}, "invalid_offset"
            )
            await failure("save_answer", {**args, "question": "x"}, "unknown_question")
            await failure(
                "save_answer",
                {**args, "question": "1.1", "text": "PRIVATE_VALUE"},
                "missing_source",
            )
            await failure(
                "save_answer",
                {**args, "question": "1.1", "abstain": True, "text": "PRIVATE_VALUE"},
                "invalid_abstention",
            )
            await failure("review_draft", args, "nothing_to_review")
            (tmp_path / "drafts" / draft / ".tta.json").write_text("PRIVATE_VALUE")
            for name in ("check_draft", "check_sources", "export_draft", "open_draft"):
                assert (await failure(name, args, "damaged_draft"))["requires_user"]
            listing = await session.call_tool("list_drafts", {})
            warning = json.loads(listing.content[0].text)["warnings"][0]
            assert warning["draft_id"] == draft and warning["requires_user"]
            assert "PRIVATE_VALUE" not in listing.content[0].text

    asyncio.run(exercise())
