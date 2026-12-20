# Continue an assay from the web app

Use this route for an existing assay, including one shared with you. If you only want to try the software, use the [practice example](../README.md#try-your-first-draft) instead.

## When an update is required

The desktop and website check their online API contract, not their software release numbers. Routine website updates do not require reinstalling the desktop. If the website requires a newer desktop, finish any work you can, stop the MCP connection, [install the current preview in a new folder](../README.md#install-once), replace the MCP settings entry and restart the connection. Your managed drafts are stored separately. If the website is older or does not report a contract version, contact the site administrator. Changing permissions or signing in repeatedly will not fix a version mismatch.

## Online scope

Choosing online does not inspect your local drafts. If access expires, reconnect in the same scope. To change scope, say “Switch to local drafts.” Returning online checks access again. Use **Disconnect** to forget saved access; switching scope alone does not revoke it.

## Author online

1. Ask to work online. Enable **creating investigations, studies and assays** and/or **saving draft answers** only if needed. If already connected, ask to change online access. This disconnects the desktop first. Replacing a grant invalidates it on other clients.
2. Ask to see available investigations, studies and questionnaires. Choose a parent or request a new one. For a new assay provide a title, description, study and questionnaire. With creation access an explicit creation request can save the entire hierarchy immediately. For a preview, say **“Prepare only”** and ask to review when ready. One browser approval covers all new levels. Nothing is created if any level fails. The plan lasts only for this session. Check **Submitting as** before approving any online change. This is the email of the account submitting the change, not necessarily the study owner. If it is wrong, cancel and reconnect with the right account. You cannot create under a parent you cannot edit. Protected demos are not authoring targets.
3. Open an editable assay and ask to prepare answers. Choose sources and request exact quotations. Your online working copy (including answer text, quotes and source paths) stays in the private sessions directory, separate from local drafts. It persists after disconnect or restart until you discard it. Do not use a shared computer account.
4. Ask to review online proposals. Check the destination and evidence for each answer. **Approve and save** queues only that version. **Skip** retains the proposal; **Reject proposal** removes only that local proposal. The MCP sends approved drafts after 10 seconds without another approval, within 60 seconds of the first queued approval, or immediately at the end of review. Use **End review** to flush approved changes. Keep the MCP running. No additional confirmation is needed. Only changed answers, abstentions and identifiers go to the website; your AI app can still see document text.
5. Ask for sync status. Check the website if a save is uncertain. There is no automatic POST retry. Formal acceptance remains on the website. Under **Local MCP access**, open your session history to restore an unchanged, editable draft or clear a new one. This creates a revision, not a deletion.

Ask to pause work to keep the copy. After switching, disconnecting or restarting, open the same assay with the same account and ask to list and resume the saved session. No old approvals are replayed. Review unsent proposals again. If a collaborator edited a proposed answer, compare with the website before starting a fresh checkout. To remove the working copy, ask to discard it and confirm in the browser. Website records and original files are unaffected. Local-only drafts never participate in background sync.

### Creation limits

The default is two new investigations, two new studies and two new assays per account in a rolling hour. Existing parents do not count. Reconnecting does not reset the limits. If a limit is reached, wait for the indicated time. Contact the ToxTempAssistant maintainer if you need a higher limit. This does not limit reading or submitting draft answers.

## Browse online without saving a local draft

1. Complete [installation](../README.md#install-once). Ask your assistant: **“Are we connected online? Connect and list my online ToxTemps.”** Signing in on the website alone does not connect your AI app.
2. In the local browser tab, click **Open Local MCP access** once. The website opens in a separate compact window or tab, depending on browser settings. If pop-ups are blocked, right-click the link and choose **Open link in new tab**. Sign in with your usual password or ORCID. Confirm your email if prompted. Open **Account → Local MCP access** if the dialog isn’t already visible.
3. If secure storage is available, choose a duration (12 hours by default, up to 31 days). Otherwise the desktop link offers a 12-hour grant and your assistant forgets it on restart. Choose **Create grant** with draft permission off for browsing. Click **Copy**, return to the **Connect your AI assistant** tab, paste there and click **Connect**. Never paste it into chat or AI settings. **Replace grant** disconnects clients using the previous one.

4. Return to chat. The assistant should detect completion and continue without a “Done” message. Some apps require permission for each status check. If your chat stops, ask **“Check my connection and list my online ToxTemps.”** You have six minutes to finish. If the timer expires or you close the tab early, ask to disconnect and then connect again. Cancel stops the attempt.

Ask **“Open the assay called Practice and show me its sections”** or **“Show the answers in the first section and give me the web review link.”** The desktop tool reads the current record without creating a working copy. The AI app sees the titles and sections you request; its chat history may retain them. Use the web link to edit online.

If a tool times out, check whether your AI app lets you extend its tool timeout to five minutes. Use the units specified by your app and restart the connection. Updating the software alone does not replace saved settings. Temporary network failures on reads get up to two retries without reopening the window. An expired or rejected grant requires your input instead.

## Stop access

**All devices:** On the website, open [Account → Local MCP access](https://toxtempassistant.vhp4safety.nl/account/mcp/) and choose **Revoke MCP access on all devices**. The next online request from each client using that grant is denied. No desktop connection is needed. Previously downloaded copies and chat history are not deleted.

**This computer:** Ask **“Disconnect my online account.”** This clears the connection and removes the saved grant if the secure store is accessible. Other running clients may still have access. Use the website to revoke the grant everywhere.

## Troubleshooting

If no browser tab appears, check that the MCP runs on the computer with your browser. On WSL, check that Windows apps can launch from WSL and localhost forwarding is enabled. If you signed in and the website did not show the dialog, click **Open Local MCP access** again from the local tab. For a terminal-only listing, use the first command below.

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