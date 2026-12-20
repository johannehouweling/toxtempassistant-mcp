"""Run desktop dialogs without sharing the MCP stdio channel."""

import json
import os
import shutil
import subprocess
import sys
from html import escape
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
    $dialog.Title = 'Select documents to share with your AI assistant'
    $dialog.Multiselect = $true
    $dialog.Filter = 'Documents|*.pdf;*.docx;*.txt;*.md|All files|*.*'
    if ($dialog.ShowDialog() -ne 'OK') { '[]'; exit }
    $paths = @($dialog.FileNames)
} else {
    $dialog = New-Object Windows.Forms.FolderBrowserDialog
    $dialog.Description = 'Choose a folder to review documents (no subfolders)'
    if ($request.mode -eq "export") { $dialog.Description = "Save exports including quotes and source names in a new subfolder" }
    if ($dialog.ShowDialog() -ne 'OK') { '[]'; exit }
    if ($request.mode -eq "export") { ConvertTo-Json -InputObject @($dialog.SelectedPath) -Compress; exit }
    $paths = @(Get-ChildItem -LiteralPath $dialog.SelectedPath -File | Where-Object {
        $_.Extension -in '.pdf','.docx','.txt','.md' -and
        $_.Name -notmatch '^(\.|~\$)' -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint)
    } | ForEach-Object { $_.FullName })
}
if ($paths.Count -lt 1 -or $paths.Count -gt 12) {
    [void][Windows.Forms.MessageBox]::Show('Select 1 to 12 supported documents at a time.')
    '[]'; exit
}
if ($request.mode -eq 'folder') {
    $message = "Allow your AI app to read these documents for $($request.title)? A cloud model may send text to its provider.`n`n" + ($paths -join "`n")
    if ([Windows.Forms.MessageBox]::Show($message,'Share with your AI assistant?','OKCancel','Question','Button2') -ne 'OK') { '[]'; exit }
}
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


MAC_DIALOG = """
function run(args) {
    const app = Application.currentApplication();
    app.includeStandardAdditions = true;
    try {
        if (args[0] === 'confirm') {
            app.displayDialog(args[1], {buttons:['Cancel','Allow'], defaultButton:'Cancel', cancelButton:'Cancel'});
            return 'approved';
        }
        const items = args[0] === 'files' ? app.chooseFile({withPrompt:args[1], multipleSelectionsAllowed:true}) : [app.chooseFolder({withPrompt:args[1]})];
        return JSON.stringify(items.map(item => item.toString()));
    } catch (error) {
        if (error.errorNumber === -128) return 'cancelled';
        throw error;
    }
}
"""


def desktop_dialog(program: str, mode: str, prompt: str) -> str | None:
    if program == "osascript":
        cmd = [program, "-l", "JavaScript", "-e", MAC_DIALOG, mode, prompt]
    elif program == "zenity":
        if mode == "confirm":
            cmd = [
                program,
                "--question",
                "--no-markup",
                "--default-cancel",
                "--text",
                prompt,
            ]
        else:
            cmd = [program, "--file-selection", "--title", prompt]
            cmd += (
                ["--multiple", "--separator=\n"] if mode == "files" else ["--directory"]
            )
    elif mode == "confirm":
        cmd = [program, "--warningcontinuecancel", "<pre>" + escape(prompt) + "</pre>"]
    else:
        cmd = [program, "--title", prompt]
        cmd += (
            ["--multiple", "--separate-output", "--getopenfilename"]
            if mode == "files"
            else ["--getexistingdirectory"]
        )
    result = subprocess.run(
        cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=300, check=False
    )
    if result.returncode == 1 and not result.stderr:
        return None
    result.check_returncode()
    text = result.stdout.decode().removesuffix("\n")
    return None if program == "osascript" and text == "cancelled" else text


def desktop_pick(mode: str, title: str) -> list[Path]:
    if sys.platform == "darwin":
        program = "osascript"
    else:
        preferred = (
            ("kdialog", "zenity")
            if "KDE" in os.getenv("XDG_CURRENT_DESKTOP", "").upper()
            else ("zenity", "kdialog")
        )
        program = next((name for name in preferred if shutil.which(name)), "")
        if not program:
            raise FileNotFoundError
    prompt = {
        "files": "Select documents to share with your AI assistant",
        "folder": "Review documents in one folder (no subfolders)",
        "export": "Save exports including quotes and source names in a new subfolder",
    }[mode]
    result = desktop_dialog(program, mode, prompt)
    if not result:
        return []
    names = json.loads(result) if program == "osascript" else result.split("\n")
    paths = [Path(name) for name in names]
    if (
        not paths
        or not all(p.is_absolute() for p in paths)
        or (mode != "files" and len(paths) != 1)
    ):
        raise ValueError("Invalid selection")
    if mode == "export":
        return paths
    if mode == "folder":
        paths = sorted(
            p
            for p in paths[0].iterdir()
            if p.is_file()
            and not p.is_symlink()
            and not p.name.startswith((".", "~$"))
            and p.suffix.lower() in {".txt", ".md", ".pdf", ".docx"}
        )
    if not 1 <= len(paths) <= 12:
        raise Problem(
            "selection_size",
            "Select 1 to 12 supported documents.",
            "Ask the researcher to choose individual PDF, DOCX, TXT or Markdown files in smaller batches.",
            user=True,
        )
    if mode == "files":
        return paths
    names_text = "\n".join(repr(str(path)) for path in paths)
    consent = f"Allow the AI app to read these documents for {title!r}? A cloud model may send text to its provider.\n\n{names_text}"
    if desktop_dialog(program, "confirm", consent) is None:
        return []
    return paths


def pick(mode: str, title: str) -> list[Path]:
    try:
        if is_wsl() or sys.platform == "win32":
            return windows_pick(mode, title)
        return desktop_pick(mode, title)
    except Problem:
        raise
    except subprocess.TimeoutExpired as error:
        raise Problem(
            "picker_timeout",
            "The picker timed out. No selection was applied.",
            "Wait for the researcher to request another attempt; do not reopen automatically.",
            user=True,
        ) from error
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        action = "export DIRECTORY" if mode == "export" else "add FILE"
        raise Problem(
            "picker_unavailable",
            "The desktop picker could not run.",
            f"Check desktop access (Zenity or KDialog on Linux), or ask the researcher to run toxtempassistant-mcp --draft ID {action} in a terminal. Never ask for paths in chat.",
            user=True,
        ) from error
