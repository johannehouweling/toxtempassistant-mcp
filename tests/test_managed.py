"""One stdio installation can create and resume independent drafts."""

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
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
            first = await call(
                "start_draft", title="First", investigation="Project", study="Pilot"
            )
            second = await call(
                "start_draft", title="Second", study_id=first["isa"]["study"]["id"]
            )
            assert first["isa"]["study"] == second["isa"]["study"]
            assert first["isa"]["investigation"] == second["isa"]["investigation"]
            assert first["isa"]["assay"] != second["isa"]["assay"]
            a, b = first["draft_id"], second["draft_id"]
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


def test_authorised_documents_stay_in_place(tmp_path, monkeypatch):
    from toxtempassistant_mcp import server

    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path / "library"))
    a, b = [tmp_path / name / "note.txt" for name in ("work", "archive")]
    for doc in (a, b):
        doc.parent.mkdir()
        doc.write_text(f"Example text for review in {doc.parent.name}.")
    selections = iter([[a, b], [], [a]])
    monkeypatch.setattr(server, "pick", lambda *args: next(selections))
    app = server.create_server()

    def call(tool, **kwargs):
        return json.loads(asyncio.run(app.call_tool(tool, kwargs))[0].text)

    draft = call("start_draft", title="One", investigation="I", study="S")["draft_id"]
    other = call("start_draft", title="Two", investigation="I", study="S")["draft_id"]
    result = call("select_sources", draft_id=draft)
    assert result["added"] == ["note.txt", "note (2).txt"]
    cancelled = call("select_sources", draft_id=draft)
    assert cancelled["cancelled"] and "do not reopen" in cancelled["next"]
    assert not call("select_sources", draft_id=draft)["added"]
    assert (
        call("read_source", draft_id=draft, name="note (2).txt")["text"] == b.read_text()
    )
    with pytest.raises(Exception, match="registered"):
        call("read_source", draft_id=other, name="note.txt")
    with pytest.raises(Exception, match="registered"):
        call("read_source", draft_id=draft, name=str(a))
    call(
        "save_answer",
        draft_id=draft,
        question="1.1",
        text="Title",
        source="note.txt",
        quote=a.read_text(),
    )
    with pytest.raises(Exception, match="cited"):
        call("remove_source", draft_id=draft, name="note.txt")
    out = call("export_draft", draft_id=draft)
    assert str(tmp_path / "work") not in Path(out["files"][0]).read_text()
    call("remove_source", draft_id=draft, name="note (2).txt")
    assert b.exists() and not list((tmp_path / "library").rglob("*.txt"))
    a.write_text("different text")
    assert call("check_sources", draft_id=draft)["sources"] == {"note.txt": "changed"}
    assert call("check_draft", draft_id=draft)["invalid"] == ["1.1"]
    finding = call("check_draft", draft_id=draft)["findings"]["1.1"]
    assert finding["code"] == "source_changed" and finding["requires_user"]
    with pytest.raises(Exception, match="invalid_evidence"):
        call("export_draft", draft_id=draft)
    a.unlink()
    assert call("check_sources", draft_id=draft)["sources"] == {"note.txt": "unavailable"}


def test_review_opens_only_human_channel(tmp_path, monkeypatch):
    from toxtempassistant_mcp import server

    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    app = server.create_server()
    tools = {t.name: t for t in asyncio.run(app.list_tools())}
    assert set(tools["review_draft"].inputSchema["properties"]) == {"draft_id"}
    assert "accept" not in tools and "sync_draft" not in tools
    draft = json.loads(
        asyncio.run(
            app.call_tool(
                "start_draft", {"title": "Review", "investigation": "I", "study": "S"}
            )
        )[0].text
    )["draft_id"]
    args = {"question": "1.1", "abstain": True, "draft_id": draft}
    asyncio.run(app.call_tool("save_answer", args))
    monkeypatch.setattr(server, "open_review", lambda folder: None)
    asyncio.run(app.call_tool("review_draft", {"draft_id": draft}))
    asyncio.run(app.call_tool("save_answer", args))
    from toxtempassistant_core import review

    monkeypatch.setattr("builtins.input", lambda prompt: "accept")
    review(tmp_path / "drafts" / draft)
    with pytest.raises(Exception, match="protected"):
        asyncio.run(app.call_tool("save_answer", args))
