# Try your first draft

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) to install the preview and a desktop AI app that supports local MCP tools. For example, in [LM Studio](https://lmstudio.ai/docs/app/mcp), load a model that supports tool use. You don’t need a ToxTempAssistant account for this example.

## 1. Install the preview

[Download the project ZIP](https://github.com/johannehouweling/toxtempassistant-mcp/archive/refs/heads/main.zip) and extract it. Open the extracted folder that contains `pyproject.toml`. Keep it somewhere you won’t move or delete it.

Open a terminal **in that folder**. On Windows, right-click inside the folder and choose **Open in Terminal** (PowerShell). On macOS or Linux, open Terminal, type `cd ` with a space, drag the folder into the window and press Enter.

Run these commands one line at a time. The first downloads the software and can take a few minutes.

```sh
uv sync --locked --all-packages --python 3.12
uv run --no-sync toxtempassistant-mcp --version
```

If you see a version number, you’re ready. Keep this terminal open. If you already have an assay online, [follow the connected guide](connected.md) instead of step 2.

## 2. Create a practice folder

The following command makes a new folder called `tta-example` in your home folder and adds one fictional note. Run it only once. If the folder already exists, choose a different name in both commands.

```sh
uv run --no-sync python -c "from pathlib import Path; p=Path.home()/'tta-example'; p.mkdir(); (p/'notes.txt').write_text('The internal title is Example record for review.', encoding='utf8'); print(p)"
uv run --no-sync toxtempassistant-mcp --folder "$HOME/tta-example" init Example notes.txt
```

The first command prints the folder location. The second prepares your draft. It’s normal for it to finish without printing anything.

## 3. Connect your AI app

Run this command in the same terminal. It prints the settings for your computer, **not** something to paste into the chat.

```sh
uv run --no-sync python -c "import json,shutil,sys; from pathlib import Path; print(json.dumps({'mcpServers':{'toxtempassistant':{'command':shutil.which('toxtempassistant-mcp'),'args':['--folder',str(Path(sys.argv[1]).resolve()),'serve']}}},indent=2))" "$HOME/tta-example"
```

In LM Studio, open the [MCP configuration editor](https://lmstudio.ai/docs/app/mcp). If you have no other servers, paste the printed settings and save. If you already have servers, add only the `toxtempassistant` entry inside the existing `mcpServers` list. Enable it in your chat. Other apps may use a different settings format.

Now [try the example prompt and check the result](../README.md#what-can-i-ask). Your app may ask permission to read the note or save files. Check that it’s using the folder you chose.

## Review your draft

Disable the ToxTempAssistant connection in your AI app before reviewing. In the same terminal, run:

```sh
uv run --no-sync toxtempassistant-mcp --folder "$HOME/tta-example" review
```

For each proposal, type `accept` to protect it locally, `reject` to remove the local proposal, or `skip` to decide later. Press Enter after each choice. Reconnect the app and ask it to export again to see the updated decisions.

- `toxtemp.md` is the readable copy. `toxtemp.jsonld` is for software that reads structured data.
- Keep the hidden `.tta.json` file with your documents. It contains the working draft. Editing an export won’t change that draft.

## Use your own files

Create a new private folder for each assay. Put the documents directly inside it. Supported files are PDFs with selectable text, Word documents (`.docx`), plain text (`.txt`) and Markdown (`.md`). Scanned images need text recognition first.

For example, if your home folder contains a folder named `My assay` with two documents, use:

```sh
uv run --no-sync toxtempassistant-mcp --folder "$HOME/My assay" init "My assay" "Method.pdf" "Notes.docx"
```

Replace the names with your own. Repeat step 3 and the review command using your new folder instead of `tta-example`. Only open one copy of a draft at a time.

## If something goes wrong

- **`uv` not found:** Install [uv](https://docs.astral.sh/uv/getting-started/installation/), close the terminal and open a new one in the project folder.
- **The assistant can’t see the note:** Ask it to list the available ToxTemp sections and source names. If `notes.txt` is missing, check the selected folder and make sure your model supports tools.
- **A source changed:** Keep your original draft. Start a new folder for revised documents so the old quotes stay tied to the original files.
