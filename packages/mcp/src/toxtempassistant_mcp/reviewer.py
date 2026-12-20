"""Human-only local review window. No review decisions enter over MCP."""

import subprocess
import sys
from functools import partial
from pathlib import Path

from toxtempassistant_core import load
from toxtempassistant_core.draft import decide
from toxtempassistant_core.problems import Problem


def open_review(folder: Path) -> None:
    child = subprocess.Popen(
        [sys.executable, "-m", "toxtempassistant_mcp.reviewer", str(folder)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        code = child.wait(timeout=1)
    except subprocess.TimeoutExpired:
        return
    if code:
        raise Problem(
            "review_unavailable",
            "The local review window could not start.",
            "Ask the researcher to run toxtempassistant-mcp --draft ID review in a terminal with the current draft ID. Do not make review decisions yourself.",
            user=True,
        )


def review_window(folder: Path) -> None:
    import tkinter as tk
    from tkinter import messagebox, ttk
    from tkinter.scrolledtext import ScrolledText

    state = load(folder)
    proposals = [
        (q, state["answers"][q["id"]])
        for q in state["questions"]
        if q["id"] in state["answers"]
    ]
    window = tk.Tk()
    window.title("ToxTempAssistant — Local review")
    heading = ttk.Label(window, wraplength=620, padding=12)
    heading.pack(fill="x")
    text = ScrolledText(window, width=78, height=20, wrap="word", padx=12, pady=12)
    text.pack(fill="both", expand=True)
    bar = ttk.Frame(window, padding=12)
    bar.pack(fill="x")
    index = 0

    def show() -> None:
        if index == len(proposals):
            window.destroy()
            return
        q, answer = proposals[index]
        heading.configure(
            text=f"{state['title']}  ·  {index + 1} of {len(proposals)}  ·  Local decisions only"
        )
        status = "Accepted locally" if answer.get("reviewed") else "Proposal"
        content = (
            f"{q['id']}  {q['text']}\n\n{status}\n{answer['text'] or 'Not in sources'}"
        )
        if answer["source"]:
            content += f"\n\nSource: {answer['source']}\n\n{answer['quote']}"
        text.configure(state="normal")
        text.delete("1.0", "end")
        text.insert("1.0", content)
        text.configure(state="disabled")
        text.yview_moveto(0)

    def choose(action: str) -> None:
        nonlocal index
        q, answer = proposals[index]
        if action != "skip":
            try:
                decide(folder, q["id"], answer, action)
            except (ValueError, OSError) as exc:
                messagebox.showerror("Could not save decision", str(exc), parent=window)
                return
        index += 1
        show()

    for label, action in [
        ("Accept locally", "accept"),
        ("Reject proposal", "reject"),
        ("Skip", "skip"),
    ]:
        ttk.Button(bar, text=label, command=partial(choose, action)).pack(
            side="left", padx=4
        )
    ttk.Button(bar, text="Close", command=window.destroy).pack(side="right")
    if proposals:
        show()
        window.mainloop()
    else:
        window.destroy()


if __name__ == "__main__":
    review_window(Path(sys.argv[1]))
