"""Desktop-only prompt. Its private pipe is not the MCP transport."""

import atexit
import re
import subprocess
import sys

from toxtempassistant_core.problems import Problem

WAIT_SECONDS = 120
ATTEMPTS = 3


def unavailable(origin: str) -> Problem:
    return Problem(
        "signin_unavailable",
        "Could not open the local connection window.",
        f"Ask the researcher to use a desktop with Tk or run toxtempassistant-mcp list {origin} in their terminal. Never request credentials in chat.",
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


def prompt(origin: str) -> None:
    import tkinter as tk
    import webbrowser
    from tkinter import ttk

    page = origin + "/account/mcp/"
    window = tk.Tk()
    window.title("ToxTempAssistant — Connect online")
    frame = ttk.Frame(window, padding=20)
    frame.pack()
    ttk.Label(
        frame, text="Allow this AI app to read your online assays?", font="TkHeadingFont"
    ).pack(anchor="w")
    ttk.Label(
        frame,
        wraplength=460,
        text=(
            "The assistant can see your accessible assay titles and requested answers, including shared work. "
            "A cloud AI may send them to its provider. This connection lasts until the grant expires or you disconnect."
        ),
    ).pack(anchor="w", pady=10)
    ttk.Button(frame, text="1. Open " + page, command=lambda: webbrowser.open(page)).pack(
        anchor="w"
    )
    ttk.Label(
        frame,
        wraplength=460,
        text=(
            "2. Sign in, then choose Local MCP access and issue a read-only personal grant. "
            "Paste it here, not in the chat. Do not enter a password."
        ),
    ).pack(anchor="w", pady=10)
    entry = ttk.Entry(frame, show="*", width=48)
    entry.pack(fill="x")
    entry.focus_set()
    warning = ttk.Label(frame, text="")
    warning.pack(anchor="w")

    def confirm() -> None:
        value = entry.get().strip()
        if not re.fullmatch(r"tta_mcp_[A-Za-z0-9_-]{1,120}", value):
            warning.configure(
                text="Use the personal grant from the Local MCP access page."
            )
            return
        sys.stdout.buffer.write(value.encode("utf8"))
        window.destroy()

    ttk.Button(frame, text="Connect for reading", command=confirm).pack(side="right")
    ttk.Button(frame, text="Cancel", command=window.destroy).pack(side="left")
    timer = ttk.Label(frame)
    timer.pack(side="left", padx=8)
    expired = False

    def wait(attempt: int) -> None:
        nonlocal expired
        if attempt > ATTEMPTS:
            expired = True
            window.destroy()
            return
        timer.configure(
            text=f"Time window {attempt}/{ATTEMPTS} ({WAIT_SECONDS // 60} min each)"
        )
        window.after(WAIT_SECONDS * 1000, wait, attempt + 1)

    wait(1)
    window.mainloop()
    if expired:
        raise SystemExit(2)


if __name__ == "__main__":
    prompt(sys.argv[1])
