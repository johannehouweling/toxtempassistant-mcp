import asyncio
import json

from toxtempassistant_mcp.server import create_server


def test_rank_all_local_candidates_and_confirm_each_level(tmp_path, monkeypatch):
    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    app = create_server()
    asyncio.run(app.call_tool("set_working_scope", {"scope": "local"}))

    def call(tool, **kwargs):
        return json.loads(asyncio.run(app.call_tool(tool, kwargs))[0].text)

    first = call(
        "start_draft", investigation="VHP4Safety", study="Study 1", title="Example"
    )
    other = call(
        "start_draft",
        investigation="Zoo",
        study="Study 2",
        title="Example",
        confirm_new="investigation",
    )
    matches = call("search_isa", level="investigation", query="VHP4Saftey")["matches"]
    assert [m["title"] for m in matches] == ["VHP4Safety", "Zoo"]
    assert matches[0]["similarity"] > 80 and matches[-1]["similarity"] < 40
    pending = call(
        "start_draft", investigation="VHP4Saftey", study="Study 2", title="Example"
    )
    assert pending["requires_user"] and pending["matches"] == matches
    pending = call(
        "start_draft", investigation=" vhp4safety ", study="Study 2", title="Example"
    )
    assert pending["level"] == "study" and pending["requires_user"]
    assert [m["title"] for m in pending["matches"]] == ["Study 1"]
    assert len(call("list_drafts")["drafts"]) == 2
    pending = call(
        "start_draft", investigation="VHP4Safety", study="Study 1", title="Example"
    )
    assert pending["matches"][0]["draft_id"] == first["draft_id"]
    assert pending["requires_user"]
    new = call(
        "start_draft",
        investigation="VHP4Safety",
        study="Study 1",
        title="Example",
        confirm_new="assay",
    )
    assert new["isa"]["study"] == first["isa"]["study"] != other["isa"]["study"]
    assert new["draft_id"] != first["draft_id"]


def test_ambiguous_exact_names_are_not_clear(tmp_path, monkeypatch):
    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    app = create_server()
    asyncio.run(app.call_tool("set_working_scope", {"scope": "local"}))

    def call(tool, **kwargs):
        return json.loads(asyncio.run(app.call_tool(tool, kwargs))[0].text)

    args = {"investigation": "Developmental Neurotoxicity", "study": "S", "title": "A"}
    first = call("start_draft", **args)
    acronym = call("search_isa", level="investigation", query="DN")
    assert (
        acronym["requires_user"] and acronym["matches"][0]["reason"] == "possible acronym"
    )
    call("start_draft", **args, confirm_new="investigation")
    result = call("start_draft", **args)
    assert (
        result["requires_user"] and not result["clear_id"] and len(result["matches"]) == 2
    )
    result = call("start_draft", title="B", study_id=first["isa"]["study"]["id"])
    assert result["level"] == "assay" and not result["created"]
    assert len(call("list_drafts")["drafts"]) == 2
