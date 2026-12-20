"""Desktop-only prompt. Its private pipe is not the MCP transport."""

import atexit
import html
import json
import re
import secrets
import subprocess
import sys
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.resources import files

from toxtempassistant_core.problems import Problem

WAIT_SECONDS = 120
ATTEMPTS = 3


def unavailable(origin: str) -> Problem:
    return Problem(
        "signin_unavailable",
        "Could not open the local connection tab.",
        f"Ask the researcher to check their default browser or run toxtempassistant-mcp list {origin} in their terminal. Never request credentials in chat.",
        user=True,
    )


class SignIn:
    """Poll one private dialog instead of holding a tools/call open for a human."""

    def __init__(self, origin: str):
        self.origin = origin
        try:
            self.child = subprocess.Popen(
                [sys.executable, "-m", "toxtempassistant_mcp.signin", origin],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise unavailable(origin) from exc
        atexit.register(self.close)

    def close(self) -> None:
        atexit.unregister(self.close)
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait()
        if self.child.stdout:
            self.child.stdout.close()

    def result(self) -> str | None:
        status = self.child.poll()
        if status is None:
            return None
        try:
            if status == 2:
                raise Problem(
                    "signin_timeout",
                    "Sign-in expired after three two-minute waits.",
                    "Ask the researcher before restarting connect_account. Never request credentials in chat.",
                    user=True,
                )
            if status or not self.child.stdout:
                raise unavailable(self.origin)
            return self.child.stdout.read().decode("utf8").strip()
        finally:
            self.close()


def request_grant(origin: str) -> SignIn:
    return SignIn(origin)


def browser_prompt(origin: str, launch: Callable[[str], bool], seconds: int) -> str:
    """Serve a single-use page on loopback; the grant never enters a URL or log."""
    assets = files("toxtempassistant_mcp").joinpath("ui")
    layout = assets.joinpath("signin.html").read_text(encoding="utf8")
    css = assets.joinpath("bootstrap.min.css").read_text(encoding="utf8")
    key = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(24)
    outcome: str | None = None
    deadline = time.monotonic() + seconds

    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, format: str, *args: object) -> None:
            pass

        def reply(self, code: int, body: bytes = b"") -> None:
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; connect-src 'self'; img-src data:; "
                f"style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'",
            )
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.headers.get("Host") != host or self.path != "/":
                self.reply(404)
                return
            page = (
                layout.replace("{{nonce}}", nonce)
                .replace("{{remaining}}", str(max(0, int(deadline - time.monotonic()))))
                .replace("{{origin}}", html.escape(origin))
                .replace("{{bootstrap}}", css)
            )
            self.reply(200, page.encode("utf8"))

        def do_POST(self) -> None:
            nonlocal outcome
            if (
                self.path != "/"
                or self.headers.get("Host") != host
                or self.headers.get("Origin") != address
                or not secrets.compare_digest(
                    self.headers.get("X-TTA-Request", "").encode(), key.encode()
                )
            ):
                self.reply(403)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if (
                    not 0 < length <= 512
                    or self.headers.get_content_type() != "application/json"
                ):
                    raise ValueError
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise TypeError
                if data.get("action") == "cancel":
                    value = ""
                elif (
                    data.get("action") == "connect"
                    and isinstance(data.get("grant"), str)
                    and re.fullmatch(r"tta_mcp_[A-Za-z0-9_-]{1,120}", data["grant"])
                ):
                    value = data["grant"]
                else:
                    raise ValueError
            except (ValueError, TypeError):
                self.reply(400)
                return
            if time.monotonic() >= deadline:
                self.reply(410)
                return
            outcome = value
            self.reply(200)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        host = f"127.0.0.1:{server.server_port}"
        address = f"http://{host}"
        if not launch(f"{address}/#{key}"):
            raise SystemExit(1)
        while outcome is None:
            server.timeout = deadline - time.monotonic()
            if server.timeout <= 0:
                raise SystemExit(2)
            server.handle_request()
    return outcome


if __name__ == "__main__":
    import webbrowser

    value = browser_prompt(sys.argv[1], webbrowser.open_new_tab, WAIT_SECONDS * ATTEMPTS)
    sys.stdout.buffer.write(value.encode("utf8"))
