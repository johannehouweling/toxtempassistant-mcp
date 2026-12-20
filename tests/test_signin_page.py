"""Exercise the local sign-in page with synthetic data only."""

from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from subprocess import TimeoutExpired
from unittest.mock import Mock

import httpx
import pytest
from toxtempassistant_mcp.signin import browser_prompt


def test_launcher_success_without_page_is_not_a_signin():
    with pytest.raises(SystemExit) as error:
        browser_prompt("https://example.org", lambda url: True, 5, launch_timeout=0.05)
    assert error.value.code == 3


def test_wsl_prefers_windows_browser(monkeypatch):
    from toxtempassistant_mcp import signin

    monkeypatch.setattr(signin, "is_wsl", lambda: True)
    monkeypatch.setattr(
        signin.shutil,
        "which",
        lambda name: "/mnt/c/Windows/explorer.exe" if name == "explorer.exe" else None,
    )
    run = Mock(return_value=Mock(returncode=1))
    monkeypatch.setattr(signin.subprocess, "run", run)
    assert signin.launch_browser("http://127.0.0.1:1234/#example")
    assert run.call_args.args[0] == [
        "/mnt/c/Windows/explorer.exe",
        "http://127.0.0.1:1234/#example",
    ]


@pytest.mark.parametrize("slow", [True, False])
def test_wsl_never_launches_twice_after_handoff(monkeypatch, slow):
    from toxtempassistant_mcp import signin

    monkeypatch.setattr(signin, "is_wsl", lambda: True)
    monkeypatch.setattr(
        signin.shutil,
        "which",
        lambda name: None if name == "wslview" else "/mnt/c/Windows/explorer.exe",
    )
    run = Mock(
        return_value=Mock(returncode=5),
        side_effect=TimeoutExpired("explorer", 4) if slow else None,
    )
    fallback = Mock()
    monkeypatch.setattr(signin.subprocess, "run", run)
    monkeypatch.setattr(signin.webbrowser, "open_new_tab", fallback)
    signin.launch_browser("http://127.0.0.1:1234/#example")
    assert run.call_count == 1
    fallback.assert_not_called()


@pytest.mark.parametrize("action", ["connect", "cancel"])
def test_browser_signin(action):
    opened = Queue()

    def launch(url):
        opened.put(url)
        return True

    ready = Mock()
    storage = "persistent" if action == "connect" else "session"
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(
            browser_prompt,
            "https://example.org",
            launch,
            20,
            ready=ready,
            storage=storage,
        )
        address, key = opened.get(timeout=10).split("#")
        assert address.startswith("http://127.0.0.1:")
        with httpx.Client(trust_env=False) as client:
            page = client.get(address)
            assert page.status_code == 200
            assert 'rel="icon"' in page.text and "data:image/svg+xml;base64," in page.text
            assert (
                "Bootstrap  v6" in page.text
                and f"https://example.org/account/mcp/?storage={storage}" in page.text
            )
            assert key not in page.text and page.headers["cache-control"] == "no-store"
            assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
            headers = {"Origin": address.rstrip("/"), "X-TTA-Request": key}
            assert not ready.called
            assert (
                client.post(
                    address, headers=headers, json={"action": "ready"}
                ).status_code
                == 200
            )
            ready.assert_called_once()
            assert client.post(address, json={"action": "cancel"}).status_code == 403
            assert (
                client.post(
                    address,
                    headers=headers,
                    json={"action": "connect", "grant": "invalid"},
                ).status_code
                == 400
            )
            assert not result.done()
            response = client.post(
                address,
                headers=headers,
                json={"action": action, "grant": "tta_mcp_example"},
            )
            assert response.status_code == 200 and "tta_mcp_example" not in response.text
        assert result.result(timeout=2) == (
            "tta_mcp_example" if action == "connect" else ""
        )
