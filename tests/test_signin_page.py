"""Exercise the local sign-in page with synthetic data only."""

from concurrent.futures import ThreadPoolExecutor
from queue import Queue

import httpx
import pytest
from toxtempassistant_mcp.signin import browser_prompt


@pytest.mark.parametrize("action", ["connect", "cancel"])
def test_browser_signin(action):
    opened = Queue()

    def launch(url):
        opened.put(url)
        return True

    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(browser_prompt, "https://example.org", launch, 5)
        address, key = opened.get(timeout=2).split("#")
        assert address.startswith("http://127.0.0.1:")
        with httpx.Client(trust_env=False) as client:
            page = client.get(address)
            assert page.status_code == 200
            assert (
                "Bootstrap  v6" in page.text
                and "https://example.org/account/mcp/" in page.text
            )
            assert key not in page.text and page.headers["cache-control"] == "no-store"
            assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
            headers = {"Origin": address.rstrip("/"), "X-TTA-Request": key}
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
