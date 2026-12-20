# Working on ToxTempAssistant MCP

Keep the README for researchers. Keep the one-time setup and first example directly in the README, troubleshooting and account instructions in the user guides, release operations in MAINTAINING.md and engineering context here. MCP_PLAN.md is a historical proposal, not a description of shipped functionality. Check code, upstream main and merged PRs before assuming a planned feature exists.

## Repository boundaries

- This independent uv workspace ships `toxtempassistant-core` and `toxtempassistant-mcp` at the same version. Never import Django or depend on a sibling checkout. Core owns offline validation, exports and file-backed drafts. The desktop package owns stdio, CLI and HTTP. The host model writes the answers; neither package should invoke an LLM.
- The separate ToxTempAssistant web repository owns ORCID login, personal grants (migration `0053_personal_mcp_grant`), database permissions, web review, sync conflict handling and the OpenAPI contract. Under `/api/preview/mcp/` the routes are `me/`, `assays/`, `assays/{id}/` and `assays/{id}/sync/`. Retain preview until the contract settles. Workspace tokens are read-only service credentials, not personal grants.
- Default stdio is a multi-draft library. `list_drafts`, `start_draft`, `open_draft`, `select_sources`, `check_sources`, `remove_source` and `review_draft` supplement `get_template`, `read_source`, `save_answer`, `check_draft`, `export_draft`. Require explicit draft IDs, never global active state. `--folder` keeps the original five tools. One writer per draft. Use `TOXTEMPASSISTANT_HOME` with an absolute temporary directory in tests. Managed drafts live in the user's local application data directory. The private `.tta.json` includes absolute source paths. Do not send those paths to the model or server.
- Every tool failure uses `isError` with safe JSON text containing `tool`, `code`, `message`, `next` and `requires_user`. Use `Problem` for expected failures; never echo raw inputs, paths, credentials or exception text. Include an actionable next step and test over stdio. Cancellation is a stop signal, not a retry request.
- Managed mode also has `get_connection_status`, `connect_account`, `disconnect_account`, `list_assays` and `open_assay`. These are optional live reads, not a checkout. Default to the public site; only the operator may set `TOXTEMPASSISTANT_ORIGIN` to a different trusted HTTPS origin. No host URL or grant as tool input. Keep access in process memory, never on disk. Never treat an empty local list as an empty online account.
- Only the researcher selects sources, destinations and review decisions. MCP can open the local review UI but never accept answers. Keep checkout and confirmed sync in the terminal. Never auto-upload. Only changed text, abstention status and concurrency identifiers may sync. The host's own filesystem and shell permissions are outside this boundary.
- Exported JSON-LD is a preview, not a lossless import or final FAIR profile. Test with synthetic documents only.

## Questionnaire history

- Questionnaire labels (`v1`, `v2`) are separate from package SemVer. Bundled v1 is the [v3.67.1 snapshot](https://github.com/johannehouweling/ToxTempAssistant/blob/v3.67.1/myocyte/ToxTemp_v1.json) of the digital transcription of Krebs et al. (2019). Do not silently change historical wording, remap answer IDs or regenerate old drafts against a new template.
- Upstream PR #372 restored v1 after changes to 4.9 and 9.3. PR #373 introduced v2 in v3.70.0; PR #376 reverted it. Verify the current upstream decision before importing another snapshot. Do not infer database state from a Git revert. Use explicit published IRIs, never construct them from an application version. Connected drafts use the checked-out questionnaire and opaque server sync token.
- Future options, not shipped: delegated OAuth with PKCE, a separately authorised remote MCP service, full FAIR profile and publication. Do not expose the local file server over HTTP.

## Checks and delivery

Use `uv sync --locked --all-packages`, `uv run --all-packages pytest -q`, Ruff and mypy as in CI. See MAINTAINING.md for wheel checks and release policy. Commit completed phases using Conventional Commits. Confirm questionnaire redistribution rights before public package publication. Keep personal notes, credentials and documents out of Git.