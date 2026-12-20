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


def test_browser_review(tmp_path, monkeypatch):
    import httpx
    from toxtempassistant_mcp import reviewer

    initialize(tmp_path, "Example", [], investigation="Project", study="Study")
    state = load(tmp_path)
    state["answers"]["1.1"] = {
        "text": "",
        "quote": "",
        "source": "",
        "status": "not_in_sources",
    }
    write(tmp_path / ".tta.json", json.dumps(state))

    def launch(url):
        base, key = url.split("/#")
        with httpx.Client(base_url=base, trust_env=False) as client:
            response = client.get("/")
            page = response.text
            assert 'rel="icon"' in page and "data:image/svg+xml;base64," in page
            assert "img-src data:" in response.headers["content-security-policy"]
            assert "Accept locally" in page
            assert "Bootstrap  v6" in page
            assert (
                "btn-solid theme-primary" in page and "btn-outline theme-danger" in page
            )
            assert "prefers-color-scheme: dark" in page and "md:col-6" in page
            assert client.post("/review", json={"action": "accept"}).status_code == 403
            client.headers.update({"Origin": base, "X-Review": key})
            item = client.post("/review", json={"action": "show"}).json()
            assert item["title"] == "Example" and item["id"] == "1.1"
            assert (
                client.post("/review", json={"action": "accept", "index": 3}).status_code
                == 409
            )
            assert client.post("/review", json={"action": "accept", "index": 0}).json()[
                "done"
            ]
        return True

    monkeypatch.setattr(reviewer, "launch_browser", launch)
    reviewer.open_review(tmp_path)
    assert load(tmp_path)["answers"]["1.1"]["reviewed"]
