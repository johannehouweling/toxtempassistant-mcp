"""One stdio installation can create and resume independent drafts."""

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_no_folder_stdio(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "toxtempassistant_mcp"],
        env={**os.environ, "TOXTEMPASSISTANT_HOME": str(tmp_path)},
        cwd=tmp_path,
    )

    async def run():
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()

            async def call(tool, **args):
                result = await session.call_tool(tool, args)
                assert not result.isError, result.content
                return json.loads(result.content[0].text)

            assert (await call("list_drafts"))["drafts"] == []
            a = (await call("start_draft", title="First"))["draft_id"]
            b = (await call("start_draft", title="Second"))["draft_id"]
            assert a != b
            await call("save_answer", draft_id=a, question="1.1", abstain=True)
            assert len((await call("check_draft", draft_id=b))["missing"]) == 77
            assert (await session.call_tool("open_draft", {"draft_id": "../"})).isError
            assert (
                await session.call_tool(
                    "save_answer", {"question": "1.1", "abstain": True}
                )
            ).isError
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            assert len((await call("list_drafts"))["drafts"]) == 2
            assert (await call("open_draft", draft_id=a))["answered"] == 1

    asyncio.run(run())
