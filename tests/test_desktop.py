import json
from subprocess import CompletedProcess
from unittest.mock import Mock

import pytest
from toxtempassistant_mcp import picker


@pytest.mark.parametrize(
    "platform,desktop,program",
    [
        ("darwin", "", "osascript"),
        ("linux", "GNOME", "zenity"),
        ("linux", "KDE", "kdialog"),
    ],
)
def test_only_folders_require_confirmation(
    monkeypatch, tmp_path, platform, desktop, program
):
    doc = tmp_path / "résumé 1.txt"
    doc.write_text("example")
    monkeypatch.setattr(picker, "is_wsl", lambda: False)
    monkeypatch.setattr(picker.sys, "platform", platform)
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", desktop)
    monkeypatch.setattr(picker.shutil, "which", lambda name: name)
    result = json.dumps([str(doc)]) if platform == "darwin" else str(doc)
    run = Mock(
        side_effect=[
            CompletedProcess([], 0, (result + "\n").encode()),
            CompletedProcess([], 0, b""),
        ]
    )
    monkeypatch.setattr(picker.subprocess, "run", run)
    assert picker.pick("files", "Study") == [doc]
    assert run.call_count == 1
    other = tmp_path / "other.txt"
    other.write_text("two")
    names = [str(doc), str(other)]
    result = json.dumps(names) if platform == "darwin" else "\n".join(names)
    run.side_effect = [CompletedProcess([], 0, (result + "\n").encode())]
    assert picker.pick("files", "Study") == [doc, other]
    folder = json.dumps([str(tmp_path)]) if platform == "darwin" else str(tmp_path)
    run.side_effect = [
        CompletedProcess([], 0, folder.encode()),
        CompletedProcess([], 1, b"", b""),
    ]
    assert picker.pick("folder", "Study") == []
    assert run.call_count == 4
    assert all(
        name in run.call_args.args[0][-1] for name in ("other.txt", "résumé 1.txt")
    )
    assert all(call.args[0][0] == program for call in run.call_args_list)
    run.reset_mock(side_effect=True)
    run.return_value = CompletedProcess([], 1, b"", b"")
    assert not picker.pick("export", "Test")
    assert run.call_count == 1


def test_no_linux_dialog_gives_terminal_recovery(monkeypatch):
    from toxtempassistant_core.problems import Problem

    monkeypatch.setattr(picker, "is_wsl", lambda: False)
    monkeypatch.setattr(picker.sys, "platform", "linux")
    monkeypatch.setattr(picker.shutil, "which", lambda _: None)
    with pytest.raises(Problem, match="export DIRECTORY"):
        picker.pick("export", "Test")


def test_export_waits_without_reopening(tmp_path, monkeypatch):
    import asyncio
    from threading import Event

    from toxtempassistant_mcp import server

    monkeypatch.setenv("TOXTEMPASSISTANT_HOME", str(tmp_path))
    monkeypatch.setattr(server, "PICK_WAIT", 0.05)
    event = Event()
    dialog = Mock(side_effect=lambda *_: [tmp_path] if event.wait(1) else [])
    monkeypatch.setattr(server, "pick", dialog)
    app = server.create_server()
    asyncio.run(app.call_tool("set_working_scope", {"scope": "local"}))

    def call(tool, **args):
        return json.loads(asyncio.run(app.call_tool(tool, args))[0].text)

    draft = call("start_draft", title="A", study="S", investigation="I")
    args = {"draft_id": draft["draft_id"], "choose_destination": True}
    assert call("export_draft", **args)["pending"]
    event.set()
    assert len(call("export_draft", **args)["files"]) == 2
    assert dialog.call_count == 1
