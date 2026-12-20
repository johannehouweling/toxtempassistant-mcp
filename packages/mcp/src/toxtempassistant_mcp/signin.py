"""Desktop-only prompt. Its private pipe is not the MCP transport."""

import atexit
import base64
import html
import json
import platform
import re
import secrets
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.resources import files

from toxtempassistant_core.problems import Problem

WAIT_SECONDS = 120
ATTEMPTS = 3
LAUNCH_TIMEOUT = 15


def connector_icon() -> str:
    """Embed the connector favicon without a remote fetch or extra local route."""
    svg = files("toxtempassistant_mcp").joinpath("ui/connector.svg").read_bytes()
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")


def is_wsl() -> bool:
    return sys.platform == "linux" and "microsoft" in platform.release().lower()


def launch_browser(url: str) -> bool:
    """On WSL use the Windows browser rather than an unconfigured Linux desktop."""
    if is_wsl():
        for name in ("wslview", "explorer.exe", "/mnt/c/Windows/explorer.exe"):
            program = shutil.which(name)
            if not program:
                continue
            try:
                subprocess.run(
                    [program, url],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=4,
                    check=False,
                )
            except OSError:
                # The executable never started; another launcher can safely try.
                continue
            except subprocess.TimeoutExpired:
                pass
            # A slow or non-zero exit can still mean Windows received the URL.
            # Only the page acknowledgement determines success; don't launch twice.
            return True
    return webbrowser.open_new_tab(url)


class LocalServer(HTTPServer):
    def server_bind(self) -> None:
        # HTTPServer's reverse lookup can stall the first launch on macOS.
        socketserver.TCPServer.server_bind(self)
        self.server_name = "127.0.0.1"
        self.server_port = self.server_address[1]


def unavailable(origin: str) -> Problem:
    return Problem(
        "signin_unavailable",
        "The browser did not confirm that the local sign-in page loaded.",
        f"Do not say a tab opened. Check the default browser on the MCP computer. On WSL check Windows browser integration and localhost forwarding. For a terminal-only listing run toxtempassistant-mcp list {origin} on that computer. Never request credentials in chat.",
        user=True,
    )


class SignIn:
    """Poll one private dialog instead of holding a tools/call open for a human."""

    def __init__(self, origin: str, storage: str):
        self.origin = origin
        try:
            self.child = subprocess.Popen(
                [sys.executable, "-m", "toxtempassistant_mcp.signin", origin, storage],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise unavailable(origin) from exc
        # Wait only for the browser acknowledgement, never for human input.
        pipe = self.child.stdout
        if pipe is None:
            self.close()
            raise unavailable(origin)
        started = threading.Event()

        def handshake() -> None:
            if pipe.readline() == b"ready\n":
                started.set()

        reader = threading.Thread(target=handshake, daemon=True)
        reader.start()
        reader.join(LAUNCH_TIMEOUT + 6)
        if not started.is_set():
            self.close()
            raise unavailable(origin)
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


def request_grant(origin: str, storage: str) -> SignIn:
    return SignIn(origin, storage)


def browser_prompt(
    origin: str,
    launch: Callable[[str], bool],
    seconds: int,
    *,
    ready: Callable[[], None] | None = None,
    launch_timeout: float = LAUNCH_TIMEOUT,
    storage: str = "session",
) -> str:
    """Serve a single-use page on loopback; the grant never enters a URL or log."""
    assets = files("toxtempassistant_mcp").joinpath("ui")
    layout = (
        assets.joinpath("signin.html")
        .read_text(encoding="utf8")
        .replace("{{favicon}}", connector_icon())
    )
    css = assets.joinpath("bootstrap.min.css").read_text(encoding="utf8")
    key = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(24)
    outcome: str | None = None
    acknowledged = False
    deadline = time.monotonic() + launch_timeout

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
                .replace("{{remaining}}", str(seconds))
                .replace(
                    "{{storage}}", "persistent" if storage == "persistent" else "session"
                )
                .replace(
                    "{{storage_help}}",
                    "Secure storage detected. Choose how long to allow access on the website."
                    if storage == "persistent"
                    else "Session only: reconnect after restarting the assistant. The grant expires after 12 hours.",
                )
                .replace("{{origin}}", html.escape(origin))
                .replace("{{bootstrap}}", css)
            )
            self.reply(200, page.encode("utf8"))

        def do_POST(self) -> None:
            nonlocal outcome, acknowledged, deadline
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
                if data.get("action") == "ready":
                    if not acknowledged:
                        acknowledged = True
                        deadline = time.monotonic() + seconds
                        if ready:
                            ready()
                    self.reply(200)
                    return
                if not acknowledged:
                    self.reply(409)
                    return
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

    with LocalServer(("127.0.0.1", 0), Handler) as server:
        host = f"127.0.0.1:{server.server_port}"
        address = f"http://{host}"
        # Some browser launchers wait until the page has actually loaded.
        threading.Thread(target=launch, args=(f"{address}/#{key}",), daemon=True).start()
        while outcome is None:
            server.timeout = deadline - time.monotonic()
            if server.timeout <= 0:
                raise SystemExit(2 if acknowledged else 3)
            server.handle_request()
    return outcome


def notify_ready() -> None:
    sys.stdout.buffer.write(b"ready\n")
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    value = browser_prompt(
        sys.argv[1],
        launch_browser,
        WAIT_SECONDS * ATTEMPTS,
        ready=notify_ready,
        storage=sys.argv[2],
    )
    sys.stdout.buffer.write(value.encode("utf8"))
