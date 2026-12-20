"""Human-only, ephemeral browser review. No decisions or browser URLs over MCP."""

import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler
from importlib.resources import files
from pathlib import Path

from toxtempassistant_core import load
from toxtempassistant_core.draft import decide
from toxtempassistant_core.problems import Problem

from .signin import LocalServer, launch_browser


def open_review(folder: Path) -> None:
    state = load(folder)
    proposals = [
        (q, state["answers"][q["id"]])
        for q in state["questions"]
        if q["id"] in state["answers"]
    ]
    assets = files("toxtempassistant_mcp").joinpath("ui")
    key = secrets.token_urlsafe(32)
    nonce = secrets.token_hex(16)
    page = (
        assets.joinpath("review.html")
        .read_text(encoding="utf8")
        .replace("{{nonce}}", nonce)
        .replace(
            "{{bootstrap}}",
            assets.joinpath("bootstrap.min.css").read_text(encoding="utf8"),
        )
        .encode()
    )
    index = 0
    finished = threading.Event()
    ready = threading.Event()
    deadline = time.monotonic() + 15

    class Review(BaseHTTPRequestHandler):
        timeout = 4

        def log_message(self, format: str, *args: object) -> None:
            pass

        def reply(self, status: int, data: dict | None = None) -> None:
            html = data is None and status == 200
            body = page if html else json.dumps(data or {}).encode()
            self.send_response(status)
            self.send_header(
                "Content-Type",
                ("text/html" if html else "application/json") + "; charset=utf-8",
            )
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self.reply(
                200 if self.path == "/" and self.headers.get("Host") == host else 404
            )

        def do_POST(self) -> None:
            nonlocal index, deadline
            if (
                self.path != "/review"
                or self.headers.get("Host") != host
                or self.headers.get("Origin") != origin
                or self.headers.get("X-Review") != key
                or self.headers.get_content_type() != "application/json"
            ):
                self.reply(403)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 512:
                    raise ValueError
                request = json.loads(self.rfile.read(length))
                if not isinstance(request, dict) or request.get("action") not in (
                    "show",
                    "accept",
                    "reject",
                    "skip",
                    "close",
                ):
                    raise ValueError
            except ValueError:
                self.reply(400)
                return
            if finished.is_set() or time.monotonic() >= deadline:
                self.reply(410)
                return
            action = request["action"]
            if action == "close":
                finished.set()
            elif action != "show":
                if (
                    not ready.is_set()
                    or type(request.get("index")) is not int
                    or request["index"] != index
                ):
                    self.reply(409)
                    return
                question, answer = proposals[index]
                if action != "skip":
                    try:
                        decide(folder, question["id"], answer, action)
                    except (ValueError, OSError):
                        self.reply(409)
                        return
                index += 1
            if finished.is_set() or index >= len(proposals):
                finished.set()
                self.reply(200, {"done": True})
                return
            deadline = time.monotonic() + 1800
            question, answer = proposals[index]
            isa = state.get("isa")
            ready.set()
            self.reply(
                200,
                {
                    "title": state["title"],
                    "parents": [isa[k]["title"] for k in ("investigation", "study")]
                    if isa
                    else [],
                    "index": index,
                    "total": len(proposals),
                    "id": question["id"],
                    "question": question["text"],
                    "text": answer["text"],
                    "source": answer["source"],
                    "quote": answer["quote"],
                    "reviewed": bool(answer.get("reviewed")),
                },
            )

    server = LocalServer(("127.0.0.1", 0), Review)
    host = f"127.0.0.1:{server.server_port}"
    origin = f"http://{host}"

    def serve() -> None:
        with server:
            server.timeout = 0.5
            while not finished.is_set() and time.monotonic() < deadline:
                server.handle_request()

    threading.Thread(target=serve, daemon=True).start()
    try:
        if launch_browser(f"{origin}/#{key}") and ready.wait(15):
            return
    except OSError:
        pass
    finished.set()
    raise Problem(
        "review_unavailable",
        "The browser did not open the local review page.",
        "Ask the researcher to run toxtempassistant-mcp --draft ID review in a terminal. Do not make review decisions yourself.",
        user=True,
    )
