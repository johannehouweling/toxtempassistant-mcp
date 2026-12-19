"""Human controls stay outside MCP."""

import json

from toxtempassistant_core import initialize, load, review, write
from toxtempassistant_mcp.connected import payload


def test_review_and_answer_only_sync(tmp_path, monkeypatch):
    quote = "Quotation withheld from the server."
    (tmp_path / "private.txt").write_text(quote)
    remote = {
        "questions": [{"id": "7", "text": "Title?"}],
        "answers": {},
        "template": "abc",
    }
    initialize(tmp_path, "test", ["private.txt"], remote)
    state = load(tmp_path)
    state["answers"]["7"] = {
        "text": "My title",
        "quote": quote,
        "source": "private.txt",
        "status": "draft",
    }
    write(tmp_path / ".tta.json", json.dumps(state))
    monkeypatch.setattr("builtins.input", lambda _: "accept")
    review(tmp_path)
    state = load(tmp_path)
    assert state["answers"]["7"]["reviewed"]
    assert payload(state) == {
        "template": "abc",
        "changes": {"7": {"revision": None, "text": "My title", "abstained": False}},
    }
