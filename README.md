# ToxTempAssistant MCP

Use your own AI assistant to draft a ToxTemp, a structured description of a test method. The assistant reads the documents you choose and suggests answers. You can check the supporting quotes and decide what to keep.

**Try it without an account.** Start with a fictional note, not a confidential document. Your first goal is to answer just one question and open the result on your computer.

## Choose how to work

| I want to… | Where to start |
| --- | --- |
| Try an example or work with my own files | [Set up the desktop preview](docs/getting-started.md) |
| Continue an assay I already have online | [Connect my account](docs/connected.md) |
| Use ToxTempAssistant without installing anything | [Open the web app](https://toxtempassistant.vhp4safety.nl/) |

The desktop preview needs an AI app that can run local tools using MCP (Model Context Protocol). The setup guide uses LM Studio as an example. You’ll need to copy a few commands into a terminal once to set it up. The web app is a separate service and does not use your desktop model.

## What can I ask?

After [one-time setup](docs/getting-started.md), keep your files where they are. Try this in chat:

> Start a local draft called Practice and let me select my example note. Answer only question 1.1 of the ToxTemp. Save the title with an exact quote from the note, check the draft, and ask where to export it. Leave the other questions unanswered.

Open **`toxtemp.md`** in the new export folder with a text editor. Look for **Example record for review** under question 1.1, followed by the quote from `notes.txt`. The other questions should still say *Unanswered*. That’s expected.

A matching quote means the words occur in the document. **You still decide whether they support the answer.** [Review your draft](docs/getting-started.md#review-your-draft) before sharing it.

## Where do my documents go?

- **Local library:** An app connected to your library can access all its drafts and their registered documents. Use only trusted apps.
- **Local draft:** This tool does not upload your files to ToxTempAssistant. Your AI app sees the text it requests. A cloud model may send that text to its provider. For confidential work, use an approved local model and check your app’s data-sharing settings.
- **Connected draft:** You choose when to send changed answers to the web app. Read them before confirming: an answer can reveal private information even when the original file is not sent.
- **Exports:** Both exported files include supporting quotes and source names. Check them before sending them to anyone.

[Installation and troubleshooting](docs/getting-started.md) · [Connected assays](docs/connected.md) · [What’s new](CHANGELOG.md) · [License](LICENSE)
