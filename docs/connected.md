# Continue an assay from the web app

Use this route for an existing assay, including one shared with you. If you only want to try the software, use the [practice example](../README.md#try-your-first-draft) instead.

1. Complete [installation](../README.md#install-once). Run the commands below in the extracted software folder.
2. Sign in to [ToxTempAssistant](https://toxtempassistant.vhp4safety.nl/) with your usual password or ORCID. Confirm your email if prompted. Open **Account → Local MCP access (preview)**.
3. Issue a personal access grant. Leave draft permission unchecked if you only want to read. The grant lasts one hour. Creating another replaces it.

**Enter your grant only at the terminal prompt.** Never paste it into a chat or the AI app’s settings. The commands below use the public ToxTempAssistant site. If your institution runs its own service, use its HTTPS address throughout.

## Find and open the assay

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