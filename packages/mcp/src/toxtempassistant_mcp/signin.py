"""Desktop-only prompt. Its private pipe is not the MCP transport."""

import subprocess
import sys

from toxtempassistant_core.problems import Problem


def request_grant(origin: str) -> str:
    try:
        result = subprocess.run(
            [sys.executable, "-m", "toxtempassistant_mcp.signin", origin],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=180,
            check=True,
        )
    except subprocess.TimeoutExpired as exc:
        raise Problem(
            "signin_timeout",
            "The local connection window timed out.",
            "Wait for the researcher to request another attempt. Never ask for a grant in chat.",
            user=True,
        ) from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise Problem(
            "signin_unavailable",
            "Could not open the local connection window.",
            f"Ask the researcher to use a desktop with Tk or run toxtempassistant-mcp list {origin} in their terminal. Never request credentials in chat.",
            user=True,
        ) from exc
    return result.stdout.decode("utf8").strip()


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
        if not value.startswith("tta_mcp_"):
            warning.configure(
                text="Use the personal grant from the Local MCP access page."
            )
            return
        sys.stdout.buffer.write(value.encode("utf8"))
        window.destroy()

    ttk.Button(frame, text="Connect for reading", command=confirm).pack(side="right")
    ttk.Button(frame, text="Cancel", command=window.destroy).pack(side="left")
    window.mainloop()


if __name__ == "__main__":
    prompt(sys.argv[1])
