# Try your first draft

Install once. You can then start a draft, choose documents and reopen previous work from your chat. **You don’t need to move your documents or create a project folder.**

## 1. Install the preview

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and an AI app that supports local MCP tools. For example, in [LM Studio](https://lmstudio.ai/docs/app/mcp), load a model that supports tools.

[Download the ZIP](https://github.com/johannehouweling/toxtempassistant-mcp/archive/refs/heads/main.zip) and extract it. Keep the extracted software somewhere permanent. Open the folder containing `pyproject.toml`.

On Windows, right-click inside it and choose **Open in Terminal**. On macOS or Linux, open Terminal, type `cd ` with a space, drag the folder into the window and press Enter. Run these commands one at a time:

```sh
uv sync --locked --all-packages --python 3.14 --managed-python
uv run --no-sync toxtempassistant-mcp config
```

The first command installs the preview. The second prints your settings. Copy those settings into the **MCP configuration** of your AI app, not the chat. In [LM Studio](https://lmstudio.ai/docs/app/mcp), open the MCP configuration editor. If you already have other servers, add only the `toxtempassistant` entry inside `mcpServers`. Save and enable the connection. Other apps may use a different settings format.

**Use this connection only with trusted apps.** It can list all your managed drafts and read the documents registered to them, including in future chats. It cannot browse arbitrary files. Separate tools in your AI app may have their own permissions.

## 2. Try it in chat

Save a plain text file called `notes.txt` anywhere you like with this one line:

> The internal title is Example record for review.

In your AI app, say:

> Start a new local ToxTemp called Practice. Let me select my note. Answer only question 1.1 with a supporting quote, then open the review window.

Select the note when the file window opens. Check the names and confirm. If you cancel, nothing is added. To add files from another location, say **“Let me choose another document for Practice.”** You can also ask to select a folder. That includes supported files directly in the folder, not subfolders. Select up to 12 files at a time.

You can use PDFs with selectable text, Word documents (`.docx`), UTF-8 plain text (`.txt`) and Markdown (`.md`). Scanned images need text recognition first. Your originals stay in place; the draft remembers their locations. If two files have the same name, the second gets a label such as `notes (2).txt` without renaming the original.

## Review your draft

In the review window, compare the proposed title with the quotation. Choose **Accept locally** to protect an answer, **Reject proposal** to remove the local suggestion or **Skip** to leave it unchanged. Close the window before asking for more edits.

Tell the assistant **“Export Practice and let me choose where to save it.”** Select a destination. Open the new `ToxTemp-…` subfolder there. `toxtemp.md` is readable in a text editor; `toxtemp.jsonld` is for software. Both include quotes. Re-export after further changes.

Next time, say **“Show my drafts and reopen Practice.”** Drafts are saved automatically on this computer, separately from exports. To work on another assay, simply ask for a new draft. For online records, see [connected assays](connected.md).

## If something goes wrong

- **No file window?** Check behind your AI app. You need a graphical desktop and Python with Tk. If you use a remote computer, the window opens on the computer running the tool.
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
