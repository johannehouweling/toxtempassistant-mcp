"""Run desktop dialogs without sharing the MCP stdio channel."""

import json
import subprocess
import sys
from pathlib import Path

from toxtempassistant_core.problems import Problem

from .signin import is_wsl

# Read titles as JSON data, never as part of the PowerShell program.
WINDOWS_DIALOG = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
[Windows.Forms.Application]::EnableVisualStyles()
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
if ($request.mode -eq 'files') {
    $dialog = New-Object Windows.Forms.OpenFileDialog
    $dialog.Title = 'Choose documents for ToxTempAssistant'
    $dialog.Multiselect = $true
    $dialog.Filter = 'Documents|*.pdf;*.docx;*.txt;*.md|All files|*.*'
    if ($dialog.ShowDialog() -ne 'OK') { '[]'; exit }
    $paths = @($dialog.FileNames)
} else {
    $dialog = New-Object Windows.Forms.FolderBrowserDialog
    $dialog.Description = 'Choose a folder to review documents (no subfolders)'
    if ($dialog.ShowDialog() -ne 'OK') { '[]'; exit }
    $paths = @(Get-ChildItem -LiteralPath $dialog.SelectedPath -File | Where-Object {
        $_.Extension -in '.pdf','.docx','.txt','.md' -and
        $_.Name -notmatch '^(\.|~\$)' -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint)
    } | ForEach-Object { $_.FullName })
}
if ($paths.Count -lt 1 -or $paths.Count -gt 12) {
    [void][Windows.Forms.MessageBox]::Show('Select 1 to 12 supported documents at a time.')
    '[]'; exit
}
$message = "Allow your AI app to read these documents for $($request.title)? A cloud model may send text to its provider.`n`n" + ($paths -join "`n")
if ([Windows.Forms.MessageBox]::Show($message,'Share with your AI assistant?','OKCancel','Question','Button2') -ne 'OK') { '[]'; exit }
ConvertTo-Json -InputObject $paths -Compress
"""


def windows_pick(mode: str, title: str) -> list[Path]:
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-STA",
            "-Command",
            WINDOWS_DIALOG,
        ],
        input=json.dumps({"mode": mode, "title": title}).encode(),
        capture_output=True,
        timeout=300,
        check=True,
    )
    names = json.loads(result.stdout)
    if (
        not isinstance(names, list)
        or len(names) > 12
        or not all(isinstance(name, str) for name in names)
    ):
        raise ValueError("Invalid picker result")
    if is_wsl():
        names = [
            subprocess.run(
                ["wslpath", "-u", name], capture_output=True, timeout=2, check=True
            )
            .stdout.decode()
            .rstrip("\r\n")
            for name in names
        ]
    if not all(Path(name).is_absolute() for name in names):
        raise ValueError("Invalid picker path")
    return [Path(name) for name in names]


def pick(mode: str, title: str) -> list[Path]:
    try:
        if mode != "export" and (is_wsl() or sys.platform == "win32"):
            return windows_pick(mode, title)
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
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        action = "export DIRECTORY" if mode == "export" else "add FILE"
        raise Problem(
            "picker_unavailable",
            "The local picker could not run. Check desktop access and Windows interop on WSL.",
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
