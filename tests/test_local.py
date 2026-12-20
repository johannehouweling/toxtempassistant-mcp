"""Offline public tool workflow."""

import asyncio
import json
import sys

import pytest
from toxtempassistant_core import initialize
from toxtempassistant_mcp.server import create_server


def test_explicit_https_origin(monkeypatch):
    from toxtempassistant_mcp.connected import client

    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr(
        "toxtempassistant_mcp.connected.getpass", lambda prompt: "example"
    )
    with client("https://example.org") as api:
        assert str(api.base_url) == "https://example.org/api/preview/mcp/"
    with pytest.raises(ValueError):
        client("http://example.org")


def test_offline(tmp_path):
    quote = "The document is for internal review only."
    (tmp_path / "notes.txt").write_text(quote)
    initialize(tmp_path, "Example", ["notes.txt"], investigation="Project", study="Pilot")
    server = create_server(tmp_path)

    async def run():
        async def call(tool, **kwargs):
            result = await server.call_tool(tool, kwargs)
            return json.loads(result[0].text)

        tools = {t.name for t in await server.list_tools()}
        assert not tools.intersection({"accept", "sync_draft", "connect"})
        section = await call("get_template", section="1")
        assert section["questions"][0]["id"] == "1.1"
        assert (await call("read_source", name="notes.txt"))["text"] == quote
        with pytest.raises(Exception, match="registered"):
            await call("read_source", name="../other.txt")
        args = {
            "question": "1.1",
            "text": "Review",
            "source": "notes.txt",
            "quote": quote,
        }
        with pytest.raises(Exception, match="quote"):
            await call(
                "save_answer",
                **{**args, "quote": "An invented quotation without evidence"},
            )
        assert (await call("save_answer", **args))["status"] == "draft"
        assert len((await call("check_draft"))["missing"]) == 76
        await call("export_draft")
        doc = json.loads((tmp_path / "toxtemp.jsonld").read_text())
        assert doc["isPartOf"]["name"] == "Pilot"
        assert doc["isPartOf"]["isPartOf"]["name"] == "Project"
        assert "Investigation: Project" in (tmp_path / "toxtemp.md").read_text()
        assert "Review" in (tmp_path / "toxtemp.md").read_text()
        assert (
            json.loads((tmp_path / "toxtemp.jsonld").read_text())["hasPart"][0][
                "acceptedAnswer"
            ]["text"]
            == "Review"
        )
        (tmp_path / "notes.txt").write_text("changed")
        assert (await call("check_draft"))["invalid"] == ["1.1"]

    asyncio.run(run())


def test_stdio_transport(tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    initialize(tmp_path, "Offline", [], investigation="Project", study="Pilot")
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "toxtempassistant_mcp", "--folder", str(tmp_path), "serve"],
        cwd=tmp_path,
    )

    async def exercise():
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            assert {t.name for t in (await session.list_tools()).tools} == {
                "get_template",
                "read_source",
                "save_answer",
                "check_draft",
                "export_draft",
            }
            result = await session.call_tool("get_template", {})
            assert len(json.loads(result.content[0].text)["sections"]) == 11

    asyncio.run(exercise())


def test_cli_local_isa(tmp_path, monkeypatch, capsys):
    from toxtempassistant_core import load
    from toxtempassistant_mcp.cli import main

    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["tta", "init", "Example"])
    with pytest.raises(SystemExit):
        main()
    sys.argv.extend(["--investigation", "Project", "--study", "Pilot"])
    main()
    draft_id = capsys.readouterr().out.split()[-1]
    first = load(tmp_path / "drafts" / draft_id)["isa"]
    sys.argv[:] = [
        "tta",
        "init",
        "Second",
        "--investigation-id",
        first["investigation"]["id"],
        "--study",
        "Follow-up",
        "--confirm-new",
        "study",
    ]
    main()
    second = load(tmp_path / "drafts" / capsys.readouterr().out.split()[-1])["isa"]
    assert first["investigation"] == second["investigation"]
    assert first["study"]["id"] != second["study"]["id"]
    sys.argv[:] = [
        "tta",
        "--folder",
        str(tmp_path),
        "init",
        "Folder",
        "--investigation",
        "Project",
        "--study",
        "Pilot",
    ]
    main()
    assert load(tmp_path)["isa"]["study"]["title"] == "Pilot"
