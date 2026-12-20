# Working with documents and drafts

[Install the preview and try your first draft](../README.md#install-once) before using your own documents.

## Organise local assays

Choose an investigation (project), a study within it and an assay title before starting. Ask “Show my local drafts grouped by investigation and study” to see existing choices. You can add an assay to an existing study, start a new study in an existing investigation, or create all three together. The assistant can search for misspelled titles. It shows all options, even weak matches, within the selected investigation or study. A unique investigation or study title that matches apart from case and whitespace is reused. Otherwise choose the intended record or confirm that you want a separate one. Even if an assay title matches exactly, decide whether to reopen it or create a different assay. Scores describe spelling similarity, not scientific identity.

Local drafts cannot yet be uploaded to an online assay, even if the names match.

Both exports include the investigation and study titles. Check these before sharing. Earlier title-only preview drafts cannot be opened by this version; export them with the earlier version before upgrading.

## Choose documents

Ask your assistant to open the file picker. Opening one or more selected files lets your AI app read their contents. A cloud model may send text to its provider. For a folder, review the complete list and confirm once. If you cancel, nothing is added. To add files from another location, say **“Let me choose another document for Practice.”** You can also ask to select a folder. That includes supported files directly in the folder, not subfolders. Select up to 12 files at a time.

You can use PDFs with selectable text, Word documents (`.docx`), UTF-8 plain text (`.txt`) and Markdown (`.md`). Scanned images need text recognition first. Your originals stay in place; the draft remembers their locations. If two files have the same name, the second gets a label such as `notes (2).txt` without renaming the original.

## Review your draft

In the local browser tab, compare each proposed answer with the quotation. Choose **Accept locally** to protect an answer, **Reject proposal** to remove the local suggestion or **Skip** to leave it unchanged. Select **End review** before asking for more edits. Decisions are saved immediately. The page expires after 30 minutes of inactivity or when the MCP stops. If the browser cannot open, use the terminal review command below.

Tell the assistant **“Export Practice and let me choose where to save it.”** Select a destination. Open the new `ToxTemp-…` subfolder there. `toxtemp.md` is readable in a text editor; `toxtemp.jsonld` is for software. Both include quotes. Re-export after further changes.

Next time, say **“Show my drafts and reopen Practice.”** Drafts are saved automatically on this computer, separately from exports. To work on another assay, simply ask for a new draft. For online records, see [connected assays](connected.md).

## If something goes wrong

- **No file window?** Check behind your AI app. On Windows or WSL, document selection uses Windows dialogs (enable Windows interop for WSL). macOS uses its built-in file dialogs. On Linux install Zenity or KDialog; KDE prefers KDialog. You have five minutes to select and confirm files. If your chat pauses, ask it to check sources for this draft, not to open another picker. If you use a remote computer, the window opens on the computer running the tool.
- **A file moved or changed?** Ask the assistant to check the sources. Restore the original at its old location, or keep the old draft and start another for the revised documents. An uncited source can be detached without deleting the file.
- **Already used the older preview?** Your `--folder` setup still works with that folder. It does not automatically import those drafts into the new list.

### Terminal fallback

If windows are unavailable, run these commands from the software folder. Replace `ID` with the draft ID printed by `drafts`, and replace the example paths with your own. Avoid editing the same draft in chat at the same time.

```sh
uv run --no-sync toxtempassistant-mcp drafts
uv run --no-sync toxtempassistant-mcp --draft ID add "$HOME/Documents/notes.txt"
uv run --no-sync toxtempassistant-mcp --draft ID review
uv run --no-sync toxtempassistant-mcp --draft ID export "$HOME/Documents"
```
