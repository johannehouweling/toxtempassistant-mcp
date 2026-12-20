# Continue an assay from the web app

Use this route for an existing assay, including one shared with you. If you only want to try the software, use the [practice example](../README.md#try-your-first-draft) instead.

## Browse online without saving a local draft

1. Complete [installation](../README.md#install-once). Ask your assistant: **“Are we connected online? Connect and list my online ToxTemps.”** Signing in on the website alone does not connect your AI app.
2. In the local browser tab, click **Open Local MCP access**. In the new tab sign in to [ToxTempAssistant](https://toxtempassistant.vhp4safety.nl/) with your usual password or ORCID. Confirm your email if prompted. Open **Account → Local MCP access**.
3. Choose a duration (12 hours by default, up to 31 days), then **Create grant** in the Local MCP access dialog. Leave draft permission off for browsing. Click **Copy**, return to the **Connect your AI assistant** tab, paste the grant there and click **Connect for reading**. Never paste it into chat or AI settings. **Replace grant** disconnects clients using the previous one.

4. When you finish, say **“I’m ready. Check my connection and list my online ToxTemps.”** The assistant can respond while you sign in. You have six minutes to finish. If the timer expires or you close the tab early, ask to disconnect and then connect again. Cancel stops the attempt.

Ask **“Open the assay called Practice and show me its sections”** or **“Show the answers in the first section and give me the web review link.”** The desktop tool reads the current record without creating a working copy. The AI app sees the titles and sections you request; its chat history may retain them. Use the web link to edit online.

If Cline reports a 60-second timeout, update the software, set `"timeout": 300` inside the `toxtempassistant` entry in Cline’s MCP settings and restart the connection. Updating the software alone does not replace saved settings. Temporary network failures get up to two retries without reopening the window. An expired or rejected grant requires your input instead.

Ask **“Disconnect my online account”** to forget the connection. When a supported OS credential store is available, the desktop client automatically remembers the verified grant for this site across restarts until its original expiry. Otherwise it stays in memory only. Ask the assistant to check connection status to see whether access is remembered. Disconnecting clears the saved grant when the store is available. This does not sign you out of the website. To revoke access, visit [Local MCP access](https://toxtempassistant.vhp4safety.nl/account/mcp/).

If the assistant only offers local drafts, update the desktop software and restart the MCP connection **without** `--folder`. The online tools are not available in v0.2.0 or in single-folder mode.

## Optional: make a local working copy

To draft answers locally and send them back later, use the terminal in the extracted software folder. Enter your grant only at the private prompt. Substitute your institution’s HTTPS address if necessary.

```sh
uv run --no-sync toxtempassistant-mcp list https://toxtempassistant.vhp4safety.nl
```

Find the number beside `id` for your assay under `assays`. Replace `42` below with that number:

```sh
uv run --no-sync toxtempassistant-mcp checkout https://toxtempassistant.vhp4safety.nl 42
```

This downloads the questions and answers, not source files. Keep the web review link and **draft ID** printed in the terminal. The draft ID is different from the assay number. In your AI app, say **“Show my drafts, open the connected assay and let me select its supporting documents.”** Check the title before continuing.

## Review and send changes

You can [review locally](getting-started.md#review-your-draft) or send proposals for review in the web app. Local acceptance does **not** mark answers accepted online. You or an authorised colleague can accept them on the web review page.

Disable the connection in your AI app. If your grant is read-only, issue a new one with draft permission. Replace `ID` with the local draft ID:

```sh
uv run --no-sync toxtempassistant-mcp --draft ID sync https://toxtempassistant.vhp4safety.nl
```

Check the destination and every answer shown. Type `SEND` to submit the changes as drafts, or press Enter to cancel. The original files and separate quote fields stay local, but answer text can contain sensitive information.

If an answer changed online, was already accepted or has documents attached, the server can refuse the whole update. Keep your draft, check out the latest assay as a new draft and compare the answers before trying again. Revoking access prevents future requests but does not remove downloaded copies.