# Continue an assay from the web app

Use this route for an existing assay, including one shared with you. If you only want to try the software, use the [practice folder](getting-started.md) instead.

1. Complete [installation](getting-started.md#1-install-the-preview). Keep the terminal open in the project folder.
2. Sign in to [ToxTempAssistant](https://toxtempassistant.vhp4safety.nl/) with your usual password or ORCID. Confirm your email if prompted. Open **Account → Local MCP access (preview)**.
3. Issue a personal access grant. Leave draft permission unchecked if you only want to read. The grant lasts one hour. Creating another replaces it.

**Enter your grant only at the terminal prompt.** Never paste it into a chat or the AI app’s settings. The commands below use the public ToxTempAssistant site. If your institution runs its own service, use its HTTPS address throughout.

## Find and open the assay

```sh
uv run --no-sync toxtempassistant-mcp list https://toxtempassistant.vhp4safety.nl
```

Find the number beside `id` for your assay under `assays`. Create a **new** folder called `My assay` in your home folder. Put your source document inside it. In this example, replace `42` with your assay number and `Method.pdf` with your file name.

```sh
uv run --no-sync toxtempassistant-mcp --folder "$HOME/My assay" checkout https://toxtempassistant.vhp4safety.nl 42 "Method.pdf"
```

This downloads the questions and existing answers, not the original documents. Save the web review link it prints. [Connect your AI app](getting-started.md#3-connect-your-ai-app), replacing `tta-example` with `My assay` in the command. Ask the assistant to show the unanswered questions before drafting anything.

## Review and send changes

You can [review locally](getting-started.md#review-your-draft) or send proposals for review in the web app. Local acceptance does **not** mark answers accepted online. You or an authorised colleague can accept them on the web review page.

Disable the connection in your AI app. If your grant is read-only, issue a new one with draft permission. Run:

```sh
uv run --no-sync toxtempassistant-mcp --folder "$HOME/My assay" sync https://toxtempassistant.vhp4safety.nl
```

Check the destination and every answer shown. Type `SEND` to submit the changes as drafts, or press Enter to cancel. The original files and separate quote fields stay local, but answer text can contain sensitive information.

If an answer changed online, was already accepted or has documents attached, the server can refuse the whole update. Keep your folder, download the latest assay into another folder and compare the answers before trying again. Revoking access prevents future requests but does not remove downloaded copies.