# ToxTempAssistant MCP preview

This is the implementation contract for the connected extension to the standalone
proposal. The first deployment is **local stdio MCP + authenticated Django API**.
The assistant supplies inference. No MCP request starts a server model job.

* One local folder per assay. Local mode needs no account and does not contact
  Django. Choose a local model and a host without cloud forwarding for privacy.
* Connected mode explicitly checks out an existing assay. Only a human at the
  terminal can send changes. Inspect the outgoing answer text: even without
  quotations or files it may disclose confidential information. No automatic sync.
* Normally the researcher reviews their own work. A collaborator with appropriate
  rights may review a shared assay. Review locally or in the web app. The preview
  keeps local decisions local; only the authenticated web review can mark an
  answer accepted on the server. Never infer human acceptance from uploaded JSON.
* Personal access is separate from a read-only WorkspaceApiToken. Keep workspace
  tokens for institutional reporting or scheduled exports limited to a workspace,
  not a person's private records or attributed changes. ORCID can sign a researcher
  into Django, but its grant is not an API grant to a desktop client.
* Iterate under `/api/preview/mcp/` before freezing `/api/v1/mcp/`. The preview
  uses short-lived personal grants. Plan delegated OAuth authorization code + PKCE
  before general distribution. A later **remote MCP** will expose a restricted
  subset over HTTPS with MCP authorization discovery and reuse Django services.
  It cannot read local paths. Do not expose the local stdio process over HTTP.

## Install from the standalone checkout

Use Python 3.12 and uv. No Django checkout or server is needed for local use.

```sh
uv sync --locked --all-packages
source .venv/bin/activate
toxtempassistant-mcp --help
```

Keep a private directory per assay outside version control. Only register files
in that directory by basename. Supported: UTF-8 TXT/Markdown, text PDF and DOCX
(no OCR). Start with a synthetic note:

```sh
folder="$HOME/tta-example"
mkdir -p "$folder"
echo 'The internal title is Example record for review.' > "$folder/notes.txt"
toxtempassistant-mcp --folder "$folder" init Example notes.txt
```

Or, **instead of init**, use a different folder to check out an existing assay.
The operator must first apply the Django migrations (including `0053_personal_mcp_grant`) on an HTTPS
deployment. Sign in normally with ORCID or password and open Account → Local MCP
access (`/account/mcp/`). Confirm your email if needed. Issue a grant with draft
permission only when needed. Each connected command prompts in your terminal;
never paste the grant into a chat, environment file or MCP configuration.

```sh
read -r -p 'ToxTempAssistant HTTPS origin: ' origin
toxtempassistant-mcp list "$origin"
read -r -p 'Assay ID from the list: ' assay
folder="$HOME/tta-assay-$assay"
mkdir -p "$folder"
echo 'The internal title is Example record for review.' > "$folder/notes.txt"
toxtempassistant-mcp --folder "$folder" checkout "$origin" "$assay" notes.txt
```

Use a separate stdio configuration per assay. Generate a configuration for a
client using `mcpServers` with the active environment and the folder above:

```sh
python - "$folder" <<'PY'
import json, shutil, sys
print(json.dumps({'mcpServers': {'toxtempassistant': {
    'command': shutil.which('toxtempassistant-mcp'),
    'args': ['--folder', sys.argv[1], 'serve']
}}}, indent=2))
PY
```

Ask the assistant to read the questionnaire, draft from the registered notes,
check the draft and export. The tools are `get_template`, `read_source`,
`save_answer`, `check_draft` and `export_draft`. The model cannot initiate a
checkout, grant access, review or upload through these tools. A general-purpose
agent with independent shell or filesystem access is outside this boundary.

Stop the server before terminal review or sync. Use one writer per folder.
`.tta.json` is private working state; `toxtemp.jsonld` and `toxtemp.md` are
regenerated exports **including quotes**. A quote match is not scientific review.

```sh
toxtempassistant-mcp --folder "$folder" review
# Connected only. Inspect the payload, then type SEND or cancel.
toxtempassistant-mcp --folder "$folder" sync "$origin"
```

Local acceptance protects a proposal from further model edits. Rejecting removes
the local proposal, not the server answer. Export again to reflect local review.
Web review can be used instead via the checkout link. Sync uploads only changed
answer text, abstention and concurrency identifiers, never an acceptance decision.
Server history attributes a draft to the grant owner with an external AI marker.
This preview does not attest model identity or sync local reviewer identity.
Accepted, document-linked, locked or conflicting answers block the whole batch.
On conflict check out a fresh folder and reconcile manually; keep your old folder.
Retrying unchanged submissions does not create duplicate history. Revoking a grant
blocks future API access but cannot erase previously downloaded data.

API details: the preview OpenAPI document describes `me/`, `assays/`,
`assays/{assay_id}/` and `assays/{assay_id}/sync/` under `/api/preview/mcp/`.
No server-side creation, file transfer, publication or remote MCP endpoint yet.
The JSON-LD export is a schema.org preview, not the final FAIR exchange profile.

## Releases

Use Conventional Commits. Green `main` builds automatically update both packages,
the exact core dependency, lockfile and changelog, tag the commit and prepare a
draft GitHub Release. `toxtempassistant-mcp --version` reports the installed version.
See [MAINTAINING.md](MAINTAINING.md) for version rules, review and publishing.

## Development and provenance

`packages/core` contains the offline library. `packages/mcp` adds the stdio
server and terminal client. Run `uv run --all-packages pytest -q` and
`uv build --all-packages`. Install both wheels together while unpublished.

The packaged v1 questionnaire is a snapshot of
[ToxTempAssistant v3.67.1](https://github.com/johannehouweling/ToxTempAssistant/blob/v3.67.1/myocyte/ToxTemp_v1.json)
(Krebs et al., ALTEX 36, 2019, 685–692). Confirm questionnaire redistribution
rights before publication. The software is AGPL-3.0-or-later.

[MCP_PLAN.md](MCP_PLAN.md) is the original design proposal, not the current
implementation contract. This README supersedes it for connected workflows.
