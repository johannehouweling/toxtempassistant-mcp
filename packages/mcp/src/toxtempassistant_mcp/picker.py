"""Run Tk on its own main thread without sharing the MCP stdio channel."""

import json
import subprocess
import sys
from pathlib import Path

from toxtempassistant_core.problems import Problem


def pick(mode: str, title: str) -> list[Path]:
    try:
        result = subprocess.run(
            [sys.executable, "-m", "toxtempassistant_mcp.picker", mode],
            input=json.dumps(title).encode(),
            capture_output=True,
            timeout=300,
            check=True,
        )
    except subprocess.TimeoutExpired as error:
        raise Problem(
            "picker_timeout",
            "The picker closed after five minutes. No selection was applied.",
            "Wait for the researcher to request another attempt; do not open a second dialog automatically.",
            user=True,
        ) from error
    except subprocess.CalledProcessError as error:
        action = "export DIRECTORY" if mode == "export" else "add FILE"
        raise Problem(
            "picker_unavailable",
            "The local picker could not run. The desktop or Python Tk support may be unavailable.",
            f"Ask the researcher to run toxtempassistant-mcp --draft ID {action} in a terminal with the current draft ID. Do not supply paths through MCP.",
            user=True,
        ) from error
    return [Path(p) for p in json.loads(result.stdout)]


def dialog(mode: str, title: str) -> list[str]:
    import tkinter as tk
    from tkinter import filedialog, messagebox

    window = tk.Tk()
    window.withdraw()
    try:
        if mode == "export":
            dest = filedialog.askdirectory(
                parent=window,
                mustexist=True,
                title="Save exports including quotes and source names in a new subfolder",
            )
            return [dest] if dest else []
        if mode == "folder":
            directory = filedialog.askdirectory(
                parent=window,
                mustexist=True,
                title="Choose a folder to review its documents (no subfolders)",
            )
            if not directory:
                return []
            paths = sorted(
                p
                for p in Path(directory).iterdir()
                if p.is_file()
                and not p.is_symlink()
                and not p.name.startswith((".", "~$"))
                and p.suffix.lower() in {".txt", ".md", ".pdf", ".docx"}
            )
            if not paths:
                messagebox.showinfo(
                    "ToxTempAssistant", "No supported documents found.", parent=window
                )
                return []
        else:
            paths = [
                Path(p)
                for p in filedialog.askopenfilenames(
                    parent=window,
                    title="Choose documents for ToxTempAssistant",
                    filetypes=[
                        ("Documents", "*.txt *.md *.pdf *.docx"),
                        ("All files", "*"),
                    ],
                )
            ]
        if not paths:
            return []
        # Individual consent matters: never approve a truncated or hidden list.
        if len(paths) > 12:
            messagebox.showinfo(
                "ToxTempAssistant",
                "Choose up to 12 files at a time using Select files.",
                parent=window,
            )
            return []
        names = "\n".join(str(path) for path in paths)
        if messagebox.askokcancel(
            "Share with your AI assistant?",
            f"Allow the AI app to read these documents for {title!r}? A cloud model may send their text to its provider.\n\n{names}",
            parent=window,
        ):
            return [str(path) for path in paths]
        return []
    finally:
        window.destroy()


if __name__ == "__main__":
    print(json.dumps(dialog(sys.argv[1], json.load(sys.stdin))))
