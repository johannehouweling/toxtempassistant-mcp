# ToxTempAssistant MCP

Use your own AI assistant to draft a ToxTemp, a structured description of a test method. Choose documents where they already are, check the quotes behind each answer and decide what to keep.

**Install once, then work in chat.** No account or project folder is needed for local drafts. Prefer not to install anything? [Use the web app](https://toxtempassistant.vhp4safety.nl/) instead of your desktop model.

## Install once

You’ll need [uv](https://docs.astral.sh/uv/getting-started/installation/) and a trusted AI app that supports local MCP tools, such as [LM Studio](https://lmstudio.ai/docs/app/mcp). Choose a model that can use tools.

1. [Download the ZIP](https://github.com/johannehouweling/toxtempassistant-mcp/archive/refs/heads/main.zip) and extract it somewhere permanent. Open the extracted folder containing `pyproject.toml`.
2. Open a terminal in that folder. On **Windows**, right-click inside the folder and choose **Open in Terminal**. On **macOS or Linux**, open Terminal, type `cd ` with a space, drag the folder into the window and press Enter.
3. Paste this command and press Enter. It installs the preview and prints your settings.

   ```sh
   uv run --locked --all-packages --no-dev --python 3.14 --managed-python toxtempassistant-mcp config
   ```

4. Copy the settings from the first `{` to the last `}` into your AI app’s **MCP settings**, not the chat. In [LM Studio’s MCP editor](https://lmstudio.ai/docs/app/mcp), if you already have other servers, add only the `toxtempassistant` entry inside `mcpServers`. Save and enable the connection.

**Already using Cline?** In MCP settings, set `"timeout": 300` alongside `command` and `args` in the `toxtempassistant` entry, then restart the connection. New settings include this five-minute limit. If another app rejects `timeout`, omit just that field.

For Linux desktop file dialogs, install Zenity or KDialog. Windows, WSL and macOS use system dialogs. Keep the extracted software in place. You can close the terminal now.

[When to update the desktop MCP](docs/connected.md#when-an-update-is-required) · Compatible website updates do not require a reinstall.

## Choose where to work

Choose **“On this computer”** or **“Connect to toxtempassistant.vhp4safety.nl”** (or your institution’s site). Choosing Connect checks for saved access and opens sign-in if necessary. If you already specified where to work, you need not say it again. The choice lasts until you explicitly switch or restart the MCP connection. Signing out does not switch you to local drafts. Switching to local does not sign you out or copy records.

Cline clients identifying themselves by name get the full tool list on startup. If your AI app sees only the two working-context tools even after choosing a scope, it may cache tools. Append `"--static-tools"` to the MCP `args` array and restart the connection. The tool list stays visible, but only operations in your chosen scope can run.

## See my online ToxTemps

Ask your assistant:

> Connect to my online ToxTempAssistant account and show my ToxTemps, including shared assays. Don’t create any local drafts.

Follow the prompts in the local browser tab. Sign in on the website, choose how long access lasts if offered, then paste the grant **back in the local tab, never in chat**. Click **Connect** and return to your chat. Your assistant should check access and continue automatically. The desktop app remembers access when secure storage is available. [See the connection steps](docs/connected.md).

Your local draft list is separate. An empty list on your computer says nothing about your online records. You can [revoke access on all devices](docs/connected.md#stop-access) from the website at any time.

## Author online

On a site with authoring enabled, ask **“Create My Test Assay online. Show me the available studies and questionnaires.”** Choose **creating records** and/or **saving draft answers** on the website when connecting. If already connected, ask to change online access. Replacing the grant affects other clients.

Choose a study, supply a description and approve the preview in your browser. To draft answers, ask to open the assay, choose documents and prepare proposals. Check the answers and quotations before approving submission. Only the website can mark answers accepted. [See online authoring and temporary workspace limits](docs/connected.md#author-online).

## Try your first draft

Save a plain text file named `notes.txt` anywhere on your computer with this one line:

> The internal title is Example record for review.

Then ask your AI assistant:

> Create a local investigation called Training, a study called Pilot and an assay called Practice. Let me choose my note. Answer only question 1.1 with an exact quote from the note, then open the local review tab.

Each local ToxTemp describes one **assay** in a **study** within an **investigation**. To reuse the same study, say “Create another local assay called Practice 2 in the same study as Practice.” This does not create or change anything online.

Select `notes.txt` and confirm. In the local review tab, look for **Example record for review** and compare it with the quote. Choose **Accept locally**, **Reject proposal** or **Skip**. End the review, then ask:

> Export Practice and let me choose where to save it.

Open `toxtemp.md` in the new `ToxTemp-…` folder. Only question 1.1 should have an answer. Next time, just say **“Show my drafts and reopen Practice.”**

For your own draft, choose a PDF with selectable text, a Word document (`.docx`), plain text or Markdown. You can select more documents from other folders without changing your settings.

## Where do my documents go?

- **Local library:** An app connected to your library can access all its drafts and their registered documents. Use only trusted apps.
- **Local draft:** This tool does not upload your files to ToxTempAssistant. Your AI app sees the text it requests. A cloud model may send that text to its provider. For confidential work, use an approved local model and check your app’s data-sharing settings.
- **Connected draft:** You choose when to send changed answers to the web app. Read them before confirming: an answer can reveal private information even when the original file is not sent.
- **Exports:** Both exported files include supporting quotes and source names. Check them before sending them to anyone.

[Working with documents and troubleshooting](docs/getting-started.md) · [Connected assays](docs/connected.md) · [What’s new](CHANGELOG.md) · [License](LICENSE)
