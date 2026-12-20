"""Synthetic online review, no Django dependency or real service."""

import json
from unittest.mock import Mock
from uuid import uuid4

import pytest
from toxtempassistant_core import initialize, load, write
from toxtempassistant_core.problems import Problem
from toxtempassistant_mcp import sync
from toxtempassistant_mcp.working import WorkingContext


@pytest.fixture
def review(tmp_path, monkeypatch):
    key = uuid4().hex
    ctx = WorkingContext(
        scope="online",
        origin="https://example.org",
        checkout=key,
        account={"account_id": 2, "drafts": True},
    )
    ids = list(map(str, range(12)))
    remote = {
        "origin": ctx.origin,
        "account_id": 2,
        "id": 7,
        "session_uuid": key,
        "template": "A",
        "answers": {},
        "questions": [
            {"id": i, "text": "Example", "section": "A", "heading": "Example"}
            for i in ids
        ],
    }
    initialize(tmp_path, "Example", [], remote)
    state = load(tmp_path)
    state["answers"] = {
        k: {"status": "not_in_sources", "text": "", "source": "", "quote": ""}
        for k in ids
    }
    write(tmp_path / ".tta.json", json.dumps(state))
    post = Mock(return_value={"revisions": {k: 20 + int(k) for k in ids}})
    timers = Mock(side_effect=lambda delay, callback: Mock(delay=delay, run=callback))
    monkeypatch.setattr(sync, "Timer", timers)
    return sync.ReviewQueue(ctx, tmp_path, state, post), post


def test_bounded_debounce_only_approved_and_no_duplicate_timer(review, monkeypatch):
    queue, post = review
    for i in range(8):
        monkeypatch.setattr(sync, "monotonic", lambda i=i: i * 8)
        queue.decide([i], False)
        if i == 0:
            first = queue.timer
            assert first.delay == 10
    first.run()
    assert not post.called and queue.timer.delay == 4
    queue.timer.run()
    assert set(post.call_args.args[1]["changes"]) == set(map(str, range(8)))
    queue.decide([], True)
    queue.timer.run()
    assert queue.done.result()["saved"] == 8 and post.call_count == 1


@pytest.mark.parametrize(
    "reason", ["switch", "stop", "edit", "account", "conflict", "unknown"]
)
def test_stop_changed_or_uncertain_writes(review, reason):
    queue, post = review
    queue.decide([1], True)
    if reason == "switch":
        queue.context.scope = "local"
    if reason == "stop":
        queue.stop()
    if reason == "account":
        queue.context.account["account_id"] = 3
    if reason == "edit":
        state = load(queue.folder)
        state["answers"]["1"]["text"] = "different"
        write(queue.folder / ".tta.json", json.dumps(state))
    if reason == "conflict":
        post.side_effect = Problem("write_conflict", "Changed", "Review again")
    if reason == "unknown":
        post.return_value = {}
    queue.timer.run()
    queue.timer.run()
    assert post.call_count == int(reason in ("conflict", "unknown"))
    assert queue.done.cancelled() or isinstance(queue.done.exception(), Problem)
    assert not load(queue.folder)["remote"]["answers"]


def test_reject_only_the_displayed_local_proposal(review):
    queue, post = review
    queue.reject(1)
    assert "1" not in load(queue.folder)["answers"]
    assert not post.called and queue.status["pending_review"] == 11
