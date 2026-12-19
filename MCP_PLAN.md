# ToxTempAssistant MCP: build plan for Claude Code

Nov 24, 2026 · @Jente Houweling

## Goal and scope

Build `toxtempassistant-mcp`: a small Python library plus an MCP server that gives any MCP-capable assistant the ToxTemp template, a draft format with evidence per answer, validation, and export. The host model writes the answers. The server supplies the questions and the checks, and calls no LLM itself.

In v1:

- The template as versioned data with a stable ID per section and question
- A draft file: answer, verbatim evidence quotes, status, and which model wrote it, stored as JSON-LD in schema.org terms
- Checks: completeness, evidence present, every quote found in the source document
- Export to JSON, Markdown, DOCX and RO-Crate, and deposit to a Zenodo community as a draft record with a reserved DOI
- Three install routes from one codebase (next section)

Not in v1: retrieval or embeddings, ontology lookup, a database, user accounts, the ReadED mapping, nanopublication export, and any sync with the Edelweiss ToxTemp database. Question IDs are designed so nanopublications can be added later without changing the draft format.

## How researchers get it

No single route reaches everyone, because providers differ in what their apps accept. Ship one local server that any MCP client can run with any model, and one hosted URL for the chat apps that only take remote servers. A plain command-line route covers assistants with no MCP support at all.

| Route | What the researcher does | Works with | Reads local SOPs | Runs on your side |
| :---- | :---- | :---- | :---- | :---- |
| A. Local server | Adds `uvx toxtempassistant-mcp` through an install button or a pasted config snippet | Any app that runs local MCP servers, with any model, including local ones | Yes | Nothing |
| B. Hosted URL | Pastes one URL into the assistant's connector settings, or asks an administrator to | Chat apps that only accept remote servers | No | A public HTTPS service |
| C. No MCP | Pastes the output of `toxtempassistant-mcp prompt` into any chat, then runs `check` and `export` on the answer. Or uses the ToxTempAssistant web app | Any assistant | By pasting | Nothing |

What each provider's app accepts today, from its own documentation:

| App | Local server | Hosted URL | Who adds it |
| :---- | :---- | :---- | :---- |
| [ChatGPT](https://developers.openai.com/api/docs/guides/developer-mode.md) | No, URL or tunnel only | Yes | The user, where the plan allows it |
| [Claude](https://claude.com/docs/connectors/custom/add-unlisted.md) | Desktop app only | Yes | The user. On Team and Enterprise, an Owner |
| [Le Chat](https://docs.mistral.ai/le-chat/knowledge-integrations/connectors/mcp-connectors) | No | Yes | An administrator. On Free, Pro and Student that is the account owner |
| [Microsoft 365 Copilot](https://learn.microsoft.com/microsoft-365/copilot/connectors/set-up-custom-Federated-connectors) | No | Yes | A Global or AI Administrator |
| [VS Code with GitHub Copilot](https://code.visualstudio.com/docs/agent-customization/mcp-servers.md) | Yes | Yes | The user |
| [LM Studio](https://lmstudio.ai/docs/app/mcp), local models | Yes | Yes | The user |
| [Gemini CLI](https://www.geminicli.com/docs/tools/mcp-server) | Yes | Yes | The user |

What this means for the design:

1. **Tools carry everything.** Some apps do not yet support resources or prompts (Le Chat lists both as unsupported), so no function depends on them. The workflow guidance is also returned by `get_template`, not only in the server instructions.
2. **Hosted tools only read.** Each is annotated read-only. ChatGPT treats a tool without that annotation as a write action and asks for confirmation.
3. **No sign-in on the hosted route.** All four chat apps accept a server without authentication, which fits a public template and a server that keeps no data.
4. **Small responses.** The template is served one section at a time and source text in bounded chunks. LM Studio warns that servers built for large hosted models can overflow a local model's context.
5. **One sentence starts it.** "Fill in a ToxTemp from the SOPs in my folder" is enough; nobody has to know tool names.
6. **One page with steps per app.** An install button or snippet for each app above, a sample SOP with its expected output, a short recording, and a note for administrators, since several apps need one to add the server.
7. **A tested-with list.** The page names the apps and models each release was tested with, and the date.
8. **Listed where people look.** The [MCP Registry](https://modelcontextprotocol.io/registry/package-types.md) (still in preview, and not tied to one provider), bio.tools, the Research Software Directory, a Zenodo DOI, and the VHP4Safety service catalogue.

The hosted route is weaker by design. It cannot see files on the researcher's machine, so it offers the template, structural checks and Markdown or JSON export, and marks all evidence as unverified. It is still the only route for researchers whose institute provides ChatGPT, Le Chat or Microsoft 365 Copilot and nothing else, so it needs a named operator rather than being dropped.

Researchers with confidential SOPs should use the local server with a local model. Then no document leaves the machine.

## Repository and architecture

Build it in a new public repository, `toxtempassistant-mcp`, separate from the web app. One core library does the work and the MCP server is a thin wrapper over it, so local and hosted use share the same code.

| What | Exact value |
| :---- | :---- |
| GitHub repository | `<owner>/toxtempassistant-mcp`, new and public. Default owner: `johannehouweling`, next to ToxTempAssistant |
| PyPI, MCP server and command line | `toxtempassistant-mcp` |
| PyPI, core library | `toxtempassistant-core`, no MCP dependency. ToxTempAssistant depends on this one |
| Import package | `toxtempassistant_core` |
| Command | `toxtempassistant-mcp` |
| MCP Registry name | `io.github.<owner>/toxtempassistant-mcp` |
| Desktop bundle | `toxtempassistant-mcp-<version>.mcpb`, attached to each GitHub release |
| Reference repository, read-only | [johannehouweling/ToxTempAssistant](https://github.com/johannehouweling/ToxTempAssistant), the source of the template text |

Fix the owner before the first release (M9). The registry name and every installed config contain it, so a later move breaks installs. An organisation account with two maintainers survives staff changes; a personal account does not.

*Diagram: One core library serves every route (architecture · three routes, one library)*

Routes A and B share one thin wrapper, route C calls the library directly, and the web app exchanges draft files with it. Deposits from any path land in the same Zenodo community.

### Layout

```
toxtempassistant-mcp/                one repository, two packages (uv workspace)
  CLAUDE.md                          rules for Claude Code
  PLAN.md                            this document, exported as Markdown
  MAINTAINING.md                     the three routine jobs
  pyproject.toml, uv.lock            workspace root
  server.json                        MCP Registry entry
  CITATION.cff, codemeta.json
  packages/
    core/                            PyPI: toxtempassistant-core, shared with the web app
      pyproject.toml                 no MCP dependency
      src/toxtempassistant_core/
        data/toxtemp_2019.json       template: sections, questions, guidance, provenance
        context/toxtempassistant-draft-1.jsonld
        model.py                     Template, Question, Draft, Answer, Evidence
        template.py                  load and look up
        draft.py                     create, load, save, upsert answers, versions
        sources.py                   text extraction, normalisation, quote check
        validate.py                  draft checks, returns a Report
        export.py                    JSON-LD, Markdown, DOCX, diff
        rocrate.py                   RO-Crate export
        deposit.py                   Zenodo draft deposit
    mcp/                             PyPI: toxtempassistant-mcp
      pyproject.toml                 depends on toxtempassistant-core, same version
      src/toxtempassistant_mcp/
        server.py                    MCP tools, resources, prompt; no logic
        cli.py                       serve, check, export, prompt, deposit, diff, review; review.html beside it is the review editor
  scripts/import_template.py         one-off import from ToxTempAssistant
  schema/toxtempassistant-draft-1.json   JSON Schema, generated from the models
  shapes/toxtempassistant-draft.ttl      SHACL shapes for the graph
  mcpb/manifest.json                 desktop bundle manifest
  tests/
  docs/                              landing page
  .github/workflows/                 ci.yml, release.yml, canary.yml
```

### Tools

| Tool | What it does | Local | Hosted |
| :---- | :---- | :---- | :---- |
| `get_template(section_id?)` | Outline of sections, or one section's questions with guidance | Yes | Yes |
| `start_draft(title, source_files)` | Creates the draft file and registers each source with its SHA-256 | Yes | No |
| `read_source(name, pages?)` | Returns the extracted text of a registered source, in bounded chunks | Yes | No |
| `save_answers(draft, answers)` | Adds or updates answers, checks each quote at once and reports the result | Yes | No |
| `check_draft(draft)` | Reports unanswered questions, missing evidence and quotes not found | Yes | Structure only |
| `export_draft(draft, format)` | Writes or returns the document: JSON, Markdown, DOCX or RO-Crate | All formats | JSON, Markdown |
| `deposit_draft(draft, documents)` | Uploads the RO-Crate to Zenodo as a draft record with a reserved DOI and returns the review link. Never publishes | Yes | No |
| `review_draft(draft)` | Returns a link to the review editor for this draft. The tool itself reviews nothing; only a person on that page can | Yes | Standalone page |

In the local profile `draft` is a file name in the working folder. In the hosted profile it is the draft object itself.

### Draft and output format

```json
{
  "@context": [
    "https://w3id.org/ro/crate/1.3/context",
    "https://w3id.org/toxtempassistant/context/v1"
  ],
  "@id": "toxtemp.jsonld",
  "@type": ["CreativeWork", "LabProtocol"],
  "name": "Assay X method description",
  "version": "1.0.0",
  "conformsTo": {"@id": "https://doi.org/10.14573/altex.1909271"},
  "license": {"@id": "https://creativecommons.org/licenses/by/4.0/"},
  "author": [
    {"@id": "https://orcid.org/0000-0000-0000-0000", "@type": "Person", "name": "..."}
  ],
  "isBasedOn": [
    {
      "@id": "sources/SOP_v4.pdf",
      "@type": "File",
      "name": "SOP version 4",
      "encodingFormat": "application/pdf",
      "sha256": "..."
    },
    {
      "@id": "urn:uuid:00000000-0000-4000-8000-000000000004",
      "@type": "CreativeWork",
      "name": "Internal validation report",
      "identifier": "sha256:..."
    }
  ],
  "wasGeneratedBy": {
    "@id": "urn:uuid:00000000-0000-4000-8000-000000000001",
    "@type": ["CreateAction", "Activity"],
    "endedAtTime": "2026-11-24T10:00:00Z",
    "used": [
      {"@id": "sources/SOP_v4.pdf"},
      {"@id": "urn:uuid:00000000-0000-4000-8000-000000000004"}
    ],
    "wasAssociatedWith": [
      {
        "@id": "urn:uuid:00000000-0000-4000-8000-000000000003",
        "@type": ["SoftwareApplication", "SoftwareAgent"],
        "name": "<model, as reported by the app>",
        "actedOnBehalfOf": {"@id": "https://orcid.org/0000-0000-0000-0000"}
      },
      {
        "@id": "https://pypi.org/project/toxtempassistant-mcp/0.1.0/",
        "@type": ["SoftwareApplication", "SoftwareAgent"],
        "name": "toxtempassistant-mcp",
        "softwareVersion": "0.1.0"
      }
    ]
  },
  "hasPart": [
    {
      "@id": "#q-3.2",
      "@type": "Question",
      "identifier": "3.2",
      "text": "...",
      "acceptedAnswer": {
        "@id": "#a-3.2",
        "@type": "Answer",
        "text": "...",
        "answerStatus": "draft",
        "wasGeneratedBy": {"@id": "urn:uuid:00000000-0000-4000-8000-000000000001"},
        "wasDerivedFrom": [
          {
            "@type": "Quotation",
            "wasQuotedFrom": {"@id": "sources/SOP_v4.pdf"},
            "selector": {
              "@type": "TextQuoteSelector",
              "exact": "...",
              "prefix": "...",
              "suffix": "..."
            },
            "evidenceCheck": "verified"
          }
        ]
      }
    }
  ]
}
```

The filled ToxTemp is one file, `toxtemp.jsonld`: it is both the working draft and the JSON export. Keys are schema.org terms for the content and W3C PROV-O terms for the provenance, so the file reads as plain JSON and parses as RDF. It uses the RO-Crate 1.3 context with ours on top, so schema.org terms get the same `http://schema.org/` IRIs as in the crate. All values above are placeholders.

- **Structure.** The document is a `CreativeWork` with a `Question` part per template question, each with an `acceptedAnswer`. These are schema.org types, so RO-Crate tools, Zenodo and search engines can read the skeleton. The document is also typed as the Bioschemas LabProtocol, the type the VHP platform and vitro-crate use for a method. The RO-Crate context does not define it, so our context maps it to [https\://bioschemas.org/draft\\\_terms/LabProtocol](https://bioschemas.org/draft\\_terms/LabProtocol), the address Bioschemas publishes for its draft types (not [https\://bioschemas.org/LabProtocol](https://bioschemas.org/LabProtocol), an older informal form). When Bioschemas releases the type it moves to [https\://bioschemas.org/terms/LabProtocol](https://bioschemas.org/terms/LabProtocol), which needs a new context version; the key in the records stays LabProtocol. `Question` and `Answer` are stable schema.org types; `Quotation` is still in schema.org's pending area.
- **Provenance in PROV-O.** The links that carry traceability use the W3C provenance ontology. An answer `wasDerivedFrom` its quotations, a quotation `wasQuotedFrom` its document, and the document and each answer `wasGeneratedBy` a drafting activity. The activity lists what it `used` and the agents it `wasAssociatedWith`.
- **AI use is explicit.** The model and this server are `SoftwareAgent` nodes, and the model `actedOnBehalfOf` a named person. A review is a second activity, associated with a person. A record therefore shows which answers a model drafted and which a person checked.
- **Where the quote sits.** Each quotation has a W3C Web Annotation `TextQuoteSelector`: the exact text plus a few words before and after it. An annotation viewer can use it to highlight the passage in the document.
- **Sources.** `File` nodes (RO-Crate's name for schema.org `MediaObject`) with `sha256`. These are the context documents in ToxTempAssistant's terms, and the files travel in the crate, so each quotation links to a document that is in the package. A source has exactly one identifier: an internal ID for a file, or an external DOI or URL.
- **Two project terms.** `answerStatus` and `evidenceCheck` have no standard term, so they live in a small versioned vocabulary whose terms resolve. schema.org's `creativeWorkStatus` could carry draft and reviewed if you want one fewer.
- **One borrowed term.** `conformsTo` is the Dublin Core term, as RO-Crate and Bioschemas use it. A search turned up no schema.org equivalent, so confirm that before changing it.
- **The context file.** A plain JSON-LD file at a permanent address that maps the keys to these vocabularies. It is never edited once published. It is not a nanopublication itself, but the definitions of the two project terms can be.
- **Question identity.** Once template question IRIs exist, each `Question` takes that IRI as its `@id`, so the same question links across every deposited ToxTemp.
- **Valid answers.** Text with at least one quotation, a reviewer's statement attributed to a named person, or `answerStatus` of `not_in_sources` with no text. `evidenceCheck` is `verified`, `not_found` or `unverified`.
- **Flat tool arguments.** The model sends plain question IDs, text and quotes. The server writes the JSON-LD.
* **Versions.** The document carries `version` and `wasRevisionOf`, and every answer has a stable `@id` that a later version can point back to. The rules are in the versioning section.
- **Reviewer statements.** Text a reviewer writes without a document behind it is recorded as that person's own statement: it carries `wasAttributedTo` the reviewer and no quotation. Every export shows it as distinct from document-backed answers.

How a source is identified, following the RO-Crate rules for data entities. `File` is RO-Crate's name for schema.org `MediaObject`.

| Case | `id` | Type | Also recorded |
| :---- | :---- | :---- | :---- |
| File in the crate | Its path relative to the crate root, percent-encoded, such as `sources/SOP_v4.pdf` | `File` | Name, media type, size, SHA-256 |
| File on the web | The absolute URL that downloads it, not a landing page | `File` | SHA-256 of the copy read, and the date read as `sdDatePublished` |
| Publication with a DOI | The DOI as a full URL, `https://doi.org/...` | `ScholarlyArticle` or `CreativeWork`, not `File` | Name |
| Withheld file with no public identifier | A `urn:uuid:` IRI, so the draft and the crate name it the same way | `CreativeWork`, not `File` | Name, and the SHA-256 as an `identifier` |

**The crate.** The deposit is an RO-Crate 1.3 crate around that file. The root is the record: a `Dataset` that carries the Zenodo DOI. `toxtemp.jsonld` and the sources are `File`s in it.

```json
{
  "@context": [
    "https://w3id.org/ro/crate/1.3/context",
    "https://w3id.org/toxtempassistant/context/v1"
  ],
  "@graph": [
    {
      "@id": "ro-crate-metadata.json",
      "@type": "CreativeWork",
      "conformsTo": {"@id": "https://w3id.org/ro/crate/1.3"},
      "about": {"@id": "./"}
    },
    {
      "@id": "./",
      "@type": "Dataset",
      "identifier": "https://doi.org/10.5281/zenodo.0000000",
      "name": "Assay X method description",
      "description": "...",
      "datePublished": "2026-11-24",
      "license": {"@id": "https://creativecommons.org/licenses/by/4.0/"},
      "author": [{"@id": "https://orcid.org/0000-0000-0000-0000"}],
      "conformsTo": [
        {"@id": "https://w3id.org/ro/wfrun/process/0.5"},
        {"@id": "https://w3id.org/toxtempassistant/profile/1"}
      ],
      "mainEntity": {"@id": "toxtemp.jsonld"},
      "hasPart": [{"@id": "toxtemp.jsonld"}, {"@id": "sources/SOP_v4.pdf"}],
      "mentions": [
        {"@id": "urn:uuid:00000000-0000-4000-8000-000000000001"},
        {"@id": "#quote-check"}
      ]
    },
    {
      "@id": "https://w3id.org/ro/wfrun/process/0.5",
      "@type": ["CreativeWork", "Profile"],
      "name": "Process Run Crate",
      "version": "0.5"
    },
    {
      "@id": "https://w3id.org/toxtempassistant/profile/1",
      "@type": ["CreativeWork", "Profile"],
      "name": "ToxTempAssistant crate profile",
      "version": "1.0"
    },
    {
      "@id": "toxtemp.jsonld",
      "@type": "File",
      "name": "Filled ToxTemp",
      "encodingFormat": "application/ld+json",
      "conformsTo": {"@id": "https://w3id.org/toxtempassistant/draft/1"}
    },
    {
      "@id": "sources/SOP_v4.pdf",
      "@type": "File",
      "name": "SOP version 4",
      "encodingFormat": "application/pdf",
      "contentSize": "...",
      "sha256": "..."
    },
    {
      "@id": "urn:uuid:00000000-0000-4000-8000-000000000004",
      "@type": "CreativeWork",
      "name": "Internal validation report",
      "identifier": "sha256:..."
    },
    {"@id": "https://orcid.org/0000-0000-0000-0000", "@type": "Person", "name": "..."},
    {
      "@id": "urn:uuid:00000000-0000-4000-8000-000000000003",
      "@type": "SoftwareApplication",
      "name": "<model, as reported by the app>"
    },
    {
      "@id": "https://pypi.org/project/toxtempassistant-mcp/0.1.0/",
      "@type": "SoftwareApplication",
      "name": "toxtempassistant-mcp",
      "softwareVersion": "0.1.0"
    },
    {
      "@id": "urn:uuid:00000000-0000-4000-8000-000000000001",
      "@type": "CreateAction",
      "name": "Drafting of the answers",
      "agent": {"@id": "https://orcid.org/0000-0000-0000-0000"},
      "instrument": {"@id": "urn:uuid:00000000-0000-4000-8000-000000000003"},
      "object": [
        {"@id": "sources/SOP_v4.pdf"},
        {"@id": "urn:uuid:00000000-0000-4000-8000-000000000004"}
      ],
      "result": {"@id": "toxtemp.jsonld"},
      "endTime": "2026-11-24T10:00:00Z"
    },
    {
      "@id": "#quote-check",
      "@type": "CreateAction",
      "name": "Check of every quotation against its source",
      "agent": {"@id": "https://orcid.org/0000-0000-0000-0000"},
      "instrument": {"@id": "https://pypi.org/project/toxtempassistant-mcp/0.1.0/"},
      "object": [{"@id": "toxtemp.jsonld"}, {"@id": "sources/SOP_v4.pdf"}],
      "result": {"@id": "toxtemp.jsonld"},
      "endTime": "2026-11-24T10:05:00Z"
    }
  ]
}
```

- **Two profiles.** The root conforms to Process Run Crate, which records how files were made as a `CreateAction` with a `SoftwareApplication` as `instrument`, and to the ToxTempAssistant crate profile. Each profile has its own entity typed `Profile`.
- **Two actions.** Drafting has the model as `instrument`; the quote check has this server. Both have the researcher as `agent`. What the AI did and what the deterministic check did stay apart.
- **Shared IRIs.** Nodes that both files describe (the drafting activity, agents, withheld documents) get absolute IRIs such as `urn:uuid:`. A `#` ID resolves against the file it is in, so it would name two different things.
- **Per-answer provenance** (PROV-O, quotations) stays in `toxtemp.jsonld`. Process Run Crate does not cover it.
- **Profile version.** Pin Process Run Crate 0.4 or 0.5 after checking which is current and which RO-Crate version it targets.

How the output meets the FAIR principles:

| Principle | How the output meets it |
| :---- | :---- |
| F1, F3 | The Zenodo DOI is the document's `id`, and the crate carries it |
| F2 | schema.org title, authors with ORCID and affiliation, dates, keywords |
| F4 | Indexed through the Zenodo community |
| A1 | Resolves over HTTPS from the DOI |
| I1 | JSON-LD 1.1, so it is RDF |
| I2 | schema.org, PROV-O, Web Annotation and Dublin Core, plus two project terms that resolve |
| I3 | Typed links to the template, the source files and the software |
| R1.1 | `license` as a URL |
| R1.2 | A `CreateAction` and PROV-O record which model drafted each answer, for whom, from which documents, and who reviewed it |
| R1.3 | RO-Crate packaging and the ToxTemp template |

### Rules that keep it maintainable

1. **Nothing to operate by default.** The local server and the command line run on the researcher's machine. Only the hosted route needs an operator, and it is one container with no sign-in and no stored data.
2. **One library, one wrapper.** `server.py` holds no logic, and the hosted profile is the same server with fewer tools registered.
3. **The template is data.** A new ToxTemp version is a new JSON file and one test, with no code change.
4. **Eight tools, frozen by a snapshot test.** A changed tool name or schema fails CI until the snapshot is updated on purpose.
5. **Six runtime dependencies.** fastmcp, pydantic, pypdf, python-docx, rocrate and httpx, with major versions pinned, `uv.lock` committed and weekly Dependabot updates.
6. **A release is one git tag.** CI publishes to PyPI, packs the bundle, attaches it to the release and updates the registry entry.
7. **Upstream breakage shows up early.** A weekly CI run tests against the newest dependency versions. FastMCP shipped 3.0 in February 2026 and 4.0 in August 2026 ([release notes](https://gofastmcp.com/docs/updates.md)).
8. **Three routine jobs, written down.** `MAINTAINING.md` covers a new template version, a dependency bump and a release.

## What the two repositories share

They share one thing: the core library, published as `toxtempassistant-core`. ToxTempAssistant installs it like any other dependency and never copies its code or data.

| Part | Lives in | Used by |
| :---- | :---- | :---- |
| Template data and question IDs | `toxtempassistant-core` | Both |
| Record format: JSON-LD context, JSON Schema, SHACL shapes | `toxtempassistant-core` | Both |
| Quote check and draft checks | `toxtempassistant-core` | Both |
| Export: JSON-LD, Markdown, DOCX, RO-Crate | `toxtempassistant-core` | Both |
| Zenodo deposit, versioning and diff | `toxtempassistant-core` | Both |
| MCP server, command line, install bundles, hosted endpoint | `toxtempassistant-mcp` | MCP routes only |
| LLM pipeline and prompts, UI, accounts, database | ToxTempAssistant | Web app only |

1. **One direction.** ToxTempAssistant imports the core. The core knows nothing about the web app or about MCP.
2. **Changes go upstream.** A fix to a shared part is made in the core, released, and then the web app raises its version pin. Never in a copy.
3. **A compatible pin.** The web app pins the core to a minor version, such as `toxtempassistant-core ~= 1.2`. The core only adds within a major version, so the pin rarely changes.
4. **The record format is the contract.** Records from both paths must pass the same check. The web app's CI exports a test record and runs `toxtempassistant-mcp check` on it.

## The ToxTempAssistant database

The database stays the web app's store and does not move into the MCP server. The two connect through the draft file format, not through shared state.

- **Why not expose it over MCP.** It would need sign-in, per-user access control and personal-data handling on the hosted route, which undoes a server that keeps no state.
- **The bridge.** The web app exports a stored ToxTemp as `toxtempassistant-draft/1` JSON and imports one (module M13). Anything in the database can then be checked, exported as an RO-Crate and deposited with the same tools, and anything drafted over MCP can be loaded into the web app.
- **One source for the template.** Once the web app imports the `toxtempassistant_core` package, question text lives in `toxtemp_2019.json` only, and the database stores answers keyed by question ID. Once the template is published as nanopublications, those are the authoritative source. The file then becomes a snapshot generated from the pinned index, so the server still works offline.
- **Uploaded documents.** Quotes can only be verified where the source files are. An export without its documents marks evidence as unverified.
- **Later, if wanted.** An MCP endpoint inside the web app, behind its existing login, for opening a stored ToxTemp from an assistant. The web app already has a read-only preview API with workspace tokens, which such an endpoint could wrap. That belongs to the web app, not to `toxtempassistant-mcp`.

Checked against the repository on 24 November 2026\. The database holds accounts and workspaces; investigations, studies and assays; versioned question sets; answers with an accepted flag, an LLM-abstained flag, linked files and full history; and records of each LLM run.

### Whether to retire it

Dropping the database is a later decision, not part of this build, and never a plain delete. The bridge is what makes it possible: once every stored ToxTemp can leave as a draft file, the database can shrink to a short-lived working store, or go entirely and leave a web app that keeps nothing.

Check three things first:

1. Whether people have stored work in it. They need an export and notice.
2. Whether accounts gate who can spend the LLM budget. If so, another gate has to replace them.
3. Whether stored records are needed for evaluation or reporting.

Deposited RO-Crates on Zenodo are the durable record either way. A project database ends with its funding.

## The Zenodo community

A ToxTempAssistant community on Zenodo is the public home for finished ToxTemps, and researchers reach it from the web app or from the MCP server.

- **Two ways in, one result.** Both paths call the same deposit function, so a record looks the same whichever one made it.
- **The researcher owns the record.** It is created in their own Zenodo account with the community preselected. They press Submit for review, and Zenodo [publishes it when a curator accepts](https://help.zenodo.org/docs/share/submit-for-review).
- **The DOI is the ID.** A deposited ToxTemp needs no internal identifier. The database, if kept, stores DOIs as pointers.
- **The community page is the index.** It lists and searches every accepted ToxTemp, with nothing for you to host.
- **Curation stays small.** A curator accepts or declines each submission, and the crate carries the check report, so a review is a glance. The [review policy](https://help.zenodo.org/docs/communities/manage-community-settings/review-policy/) can also let members publish without review.
- **Scope the name.** Present it as ToxTemps made with ToxTempAssistant, not as the ToxTemp archive, and tell BfR it exists. A published record can be added to further communities, so an official archive later costs nothing.

## Versioning a filled ToxTemp

A published version never changes. Each version has its own DOI, and one further DOI stands for the whole series.

| Level | Identifier | Changes when |
| :---- | :---- | :---- |
| The ToxTemp as a whole | Zenodo concept DOI, which resolves to the latest version | Never |
| A published version | Its own version DOI, and a version number in the file | A new version is deposited |
| A single answer | A stable `id` within its version | With its version |
| A working draft | The file's hash and modified date | Every save |

1. **Published means frozen.** Zenodo lets a record's metadata be edited after publication, but not its files or its DOI. The JSON-LD file is therefore the authority, and any change to the content is a new version.
2. **Cite the right DOI.** A dossier cites the version DOI, so the text it relied on cannot move. General references use the concept DOI.
3. **Each version points back.** The document `wasRevisionOf` the previous version's DOI, and each changed answer `wasRevisionOf` the answer it replaces. An unchanged answer keeps pointing at the activity that first produced it, so the age of every answer is visible.
4. **Each version says why.** A revision is an activity with a person, a date and a one-line reason. The version number has two parts: the first rises when the method itself changed, the second when only the reporting improved.
5. **What triggers a version.** A revised context document, where the recheck lists the answers affected. A template migration. A review. A correction.
6. **Differences are computed, not described.** `toxtempassistant-mcp diff` compares two versions question by question: answers added, changed and removed, evidence gained and lost, and status changes. The summary goes into the deposit description.
7. **Drafts keep local history.** One snapshot per session in a history folder beside the draft, so work between published versions can be compared and recovered.

To check on Zenodo: whether a new version of a record that is already in the community needs curator review again.

## Future-proofing

The record has to outlive everything that produced it: the model, MCP, this server, the web app and the template version. The test is that someone with none of this software can open a record, see which question each claim answers, check it against the document, and map it to the template in force by then.

| What will change | What keeps a record valid | Where in the plan |
| :---- | :---- | :---- |
| The model | Every record names the model and the software. A fixed control set is rerun before a model is listed as tested | Format, human track |
| The protocol and the apps | The library, the command line and the file format are the product. MCP is one adapter | Architecture rules |
| The template | Templates are data with versioned IDs. Nothing in code names ToxTemp, so a revised ToxTemp, ReadED or the PARC reporting template is another data file | M1 |
| What counts as sufficient | Sufficiency rules are versioned data too, and each record states which rule set it passed | M4 |
| How templates relate | Crosswalks between questions are published, citable data. Old records are mapped forward, not rewritten | M16 |
| The context documents | Quotes are stored with the text around them, so they can be found again in a revised SOP. A recheck lists the claims whose evidence is gone | M3 |
| Who vouches for it | Each answer records what drafted it and who reviewed it. Only a person can mark an answer reviewed | M2 |
| The software and its maintainers | The format is a written specification and an RO-Crate profile with a conformance suite, so a second implementation is possible | M17 |
| The infrastructure | Records live on Zenodo under DOIs. Nothing depends on a server you run | Zenodo community |

## Working rules for Claude Code

One module per session. Each module has a goal, a build list and a done check, and the session ends when the done check passes.

Start every session with:

```
Read CLAUDE.md and PLAN.md. Do module M<n> only. Show your plan for the module before writing code. Stop when its done check passes and summarise what changed.
```

Put this in `CLAUDE.md` at the repository root:

```
# toxtempassistant-mcp

Read PLAN.md before any work. Work on one module at a time.

## Rules
- packages/core is shared with the ToxTempAssistant web app. It never imports an MCP library and never refers to the web app. server.py holds no logic.
- Nothing in core code names a specific template. ToxTemp is data, and the template ID is an argument.
- The server makes no LLM calls and sends no telemetry. Its only network call is the Zenodo deposit, made when the user asks for it.
- The deposit code creates draft records only. Nothing in this codebase submits or publishes a record.
- A published version is never modified. Any change to content is a new version with wasRevisionOf set on the document and on each changed answer.
- No MCP tool can mark an answer as reviewed. Only a person can, through the review editor, the command line or the web app. The review editor is one self-contained HTML file with no build step; it records decisions and edits only, and all checks stay in the core.
- Tokens come from the environment, never from tool arguments, and are never logged or returned.
- Never write or edit ToxTemp question or guidance text by hand. It comes from scripts/import_template.py only.
- Output JSON is JSON-LD. Vocabulary order: schema.org for content, W3C PROV-O for provenance, W3C Web Annotation for quote selectors, Dublin Core for conformsTo, the project vocabulary only for what none of these has. No ad-hoc keys. Check every term against its published vocabulary before using it.
- Every answer records what generated it and what it was derived from. Never write an answer without that provenance.
- The record format only grows within a major version. Never edit a published context or change what a term means.
- Runtime dependencies: core has pydantic, pypdf, python-docx, rocrate, httpx; mcp adds fastmcp. Ask before adding one. rdflib and pyshacl are allowed in tests only.
- Provider-neutral: everything must work in a client that supports tools only. Resources, prompts and URL-mode elicitation are optional extras. No sampling or roots.
- Tool schemas stay flat: strings, numbers, booleans and arrays of simple objects. No union types.
- Nothing in code, tool descriptions or docs names one assistant as the default.
- File tools read and write only inside the working folder (TOXTEMPASSISTANT_WORKDIR). Reject any other path.
- Tests come with the code. Fixtures are synthetic; no real lab documents in the repo.
- Check current docs before using FastMCP, MCPB, the MCP Registry or the Zenodo API.
- One commit per module: "M<n>: <what>".

## Commands
- uv sync
- uv run pytest -q
- uv run ruff check . && uv run ruff format --check .
- uv run toxtempassistant-mcp --help
```

## Modules: core library

Eight modules build the library, with no MCP code in it. Each depends only on the ones before it.

### M0 Scaffold

**Goal:** an empty package with tests and CI.

- `uv workspace with packages/core and packages/mcp`, Python 3.11 or later, packages/core/`src/toxtempassistant_core/`, console script `toxtempassistant-mcp`
- ruff and pytest; `ci.yml` runs lint and tests on Linux, macOS and Windows
- `CLAUDE.md`, `PLAN.md`, README stub, `LICENSE`, `CITATION.cff`, `codemeta.json`, Dependabot config
- Check that the name `toxtempassistant-mcp` is free on PyPI

**Done when:** CI is green on all three systems with one smoke test.

### M1 Template

**Goal:** the ToxTemp template as one versioned JSON file with stable IDs.

- `scripts/import_template.py` reads myocyte/ToxTemp\_v1.json from a local clone of ToxTempAssistant (sections, subsections, question, guidance and RISK-HUNT3R label) and writes `data/toxtemp_2019.json`
- Per question: `id`, `section_id`, `position`, `text`, `guidance`, optional `iri`
- File header: template version, source DOI `10.14573/altex.1909271`, the erratum reference, and a licence field left empty for the human track, and the trusty URI of the nanopublication index once the file is built from one
- `template.py`: `load_template()`, `get_section()`, `get_question()`
* The template schema is generic. Nothing in code names ToxTemp: the template ID is an argument, and a second template is a second data file

**Done when:** tests confirm unique IDs, every question in a section, and a question count equal to the source (expected 77, per the ToxTempAssistant paper).

**Stop here** for a human check of the JSON against the published template.

### M2 Draft

**Goal:** the draft format and its file handling.

- Models `Draft`, `Answer`, `Evidence`, `SourceRef` in `model.py`, serialised as compact JSON-LD with schema.org keys through field aliases. A source reference has exactly one identifier: an internal ID for a file, or an external DOI or URL for a document held elsewhere. The model rejects one with both or neither. The exact form for each case is in the table under the draft format
- `context/toxtempassistant-draft-1.jsonld`: the aliases `id` and `type`, `conformsTo`, the PROV-O and Web Annotation terms, and the two project terms. It ships in the package and is published at the w3id address
- No JSON-LD processor at runtime. The context is fixed, so the code writes the compact form directly
- `draft.py`: `new_draft()`, `load()`, `save()` with atomic write, `upsert_answers()`
- `schema/toxtempassistant-draft-1.json` generated from the models, and `shapes/toxtempassistant-draft.ttl` with SHACL shapes for the graph
* `answerStatus` has three values: `draft`, `reviewed` and `not_in_sources`. A reviewed answer records the reviewer's ORCID and the date. No MCP tool can set it. A person does, in the review editor, or through `toxtempassistant-mcp review` or the web app
- Versioning fields: `version`, `wasRevisionOf` on the document and on each changed answer, and a stable `id` per answer. `new_version()` turns a published record into a new draft with these set, and `save()` keeps one snapshot per session in a history folder

**Done when:** tests cover round-trip, upsert, and rejection of both invalid shapes: text without evidence, and `not_in_sources` with text. One test parses the file with rdflib and finds the expected triples, and pyshacl validates it against the shapes. Both are test-only dependencies.

### M3 Sources and quote check

**Goal:** show that a quote is in a document.

- `sources.py`: `extract_text(path)` for PDF, DOCX, TXT and Markdown, cached by SHA-256 beside the draft
- `normalise()`: Unicode NFKC, lower case, whitespace collapsed, line-end hyphenation joined
- `find_quote(text, quote)` returns `verified` or `not_found`. Quotes under 20 characters are rejected
- `read_pages(path, start, end)` returns text in bounded chunks, so a small local model is not flooded
* Each quotation also stores a few words before and after it, and the page. A recheck against a revised document reports which quotes still match and which claims have lost their evidence

**Done when:** tests pass on a synthetic SOP in all four formats, including a quote that breaks across a line.

### M4 Checks

**Goal:** one report that says what is missing.

- `validate.py`: `check_draft(draft, template, source_dir=None)` returns a `Report`
- Findings per question: `unanswered`, `no_evidence`, `quote_not_found`, `unknown_source`, `unknown_question`
- Without `source_dir`, evidence is marked `unverified` and is not an error
- Command line: `toxtempassistant-mcp check <draft>`
* Sufficiency rules per question live in the template data, with a version, and the report names the rule set it applied. The first rule set is the simple one: answered, with verified evidence

**Done when:** there is one test per finding, and the report renders as JSON and as a short text summary.

### M5 Export: JSON, Markdown, DOCX

**Goal:** a document a toxicologist can read and send.

- `export.py`: `to_json()`, `to_markdown()`, `to_docx()`. The JSON export is the JSON-LD draft itself, pretty-printed with a stable key order
- Layout for Markdown and DOCX: section heading, question, answer, then each evidence item as source name plus quote
- Unanswered, `not_in_sources` and unverified items are labelled in the output. A header records template version, date, client and model
- Command line: `toxtempassistant-mcp export <draft> --format <name>`
- Command line: `toxtempassistant-mcp prompt <section>` prints the questions, the answer rules and the JSON shape as plain text, for assistants with no MCP support
* Command line: `toxtempassistant-mcp diff <a> <b>` compares two versions question by question and prints a summary

**Done when:** golden-file tests pass for JSON and Markdown, and the DOCX opens and contains every question ID.

### M6 Export: RO-Crate

**Goal:** the same document as a crate with provenance.

- `rocrate.py` with ro-crate-py: an RO-Crate 1.3 crate as shown under Draft and output format, with `toxtemp.jsonld` as `mainEntity` and the Zenodo DOI on the root `Dataset`
- The crate metadata points at the draft's own nodes by their IRIs instead of copying them. Nothing is mapped twice. It adds the two `CreateAction`s that Process Run Crate expects: drafting with the model as `instrument`, the quote check with this server
- The context documents go into the crate as files with their SHA-256, so every claim links through its quotation to a document that is in the package. A document that has its own DOI or URL can be referenced by that identifier instead. A document that must not be shared stays in the metadata as name and hash, and the link from the claim is kept
- Question IRIs are written when the template has them

**Done when:** the crate passes rocrate-validator on RO-Crate 1.3 and on the Process Run Crate profile, and the check command run on the unpacked crate verifies every quote again from the files inside it.

### M7 Deposit to Zenodo

**Goal:** put the RO-Crate on Zenodo as a draft record that the researcher reviews and publishes.

- `deposit.py`: creates a draft record in the researcher's own Zenodo account, reserves its DOI, writes the DOI into the draft as its `id` and into the crate, uploads the zipped crate with its check report and the exported document, and returns the review link
- Sets the ToxTempAssistant community as the review target, then stops. The researcher presses Submit for review on Zenodo, and the record is published when a curator accepts it
- It never submits or publishes. A published Zenodo record is permanent, so that step stays with people
- The DOI is the record's external ID from then on: printed in every export, and reused so a revised ToxTemp becomes a new version, not a second record
- Record metadata comes straight from the draft's schema.org fields: `name`, `author` with ORCID and affiliation, `description`, `license` and `keywords`, plus related identifiers for the ToxTemp paper and for this software's DOI
- Token from the environment (`ZENODO_TOKEN`), never from a tool argument or the chat. Base URL and community are configurable, so the Zenodo sandbox and other InvenioRDM repositories work
- Deposit takes a required choice on the context documents, include them or leave them out, with no default, so the assistant has to ask the researcher. Zenodo records are public, and SOPs or publisher PDFs may not be shareable. Documents left out stay in the record as name and hash. A verbatim quote still discloses part of a document, so for a document left out the researcher also chooses whether its quotes are published as text or as hashes. The result lists every file that was sent
- Command line: `toxtempassistant-mcp deposit <draft> --sandbox`
- The web app calls the same function, so records from both paths look the same
* For a ToxTemp that already has a DOI, deposit creates a new version of the same Zenodo record, with the reason and the diff summary in its description. It never touches a published version

**Done when:** tests pass against a mocked API, and one manual run creates a draft record on the Zenodo sandbox.

## Modules: server and delivery

Six modules turn the library into something researchers can install. M8 to M11 need no hosting, M12 needs an operator, and M13 lives in the web app's repository.

### M8 MCP server

**Goal:** the eight tools, usable from any MCP client.

- Read the current FastMCP documentation first, and pin the major version
- `server.py`: the tools from the table, resources `toxtempassistant://template` and `toxtempassistant://question/{id}`, a prompt `fill_toxtemp`, and server instructions that describe the workflow in plain language
- `get_template` also returns the workflow steps, for apps that ignore server instructions
- Tool descriptions are written for a toxicologist, not a developer. Read-only tools carry the read-only annotation, and `deposit_draft` is marked as acting on an external system
- Working folder from `TOXTEMPASSISTANT_WORKDIR`. Every path argument is resolved, and rejected if it falls outside
- `--http` starts the hosted profile, which registers only `get_template`, `check_draft` and `export_draft`
- Snapshot test of tool names and schemas
* `start_draft` accepts an existing record to revise. The new draft starts from it, and unchanged answers keep their provenance

The workflow the server teaches:

1. Get the template outline.
2. Start a draft and register the source files.
3. For each section, read the questions, read the sources and save answers. Every answer needs a verbatim quote or the status `not_in_sources`.
4. Check the draft and fix what the report lists.
5. Export. Deposit only when the researcher asks.

**Done when:** an in-memory client test runs the whole flow on the synthetic SOP, and manual runs succeed in two apps from different providers, one of them with a local model.

### M8a Review editor

**Goal:** a person reviews and edits answers through a channel the model cannot write to.

- One self-contained HTML file, produced by a small Python script that inlines the styles. No Node build, and nothing loaded from a CDN at runtime. It is the only user interface in this repository
- **Same look as the ToxTempAssistant answer page.** It reuses that app's compiled Bootstrap 6 stylesheet, including the orange theme colour, the same Bootstrap Icons, and the light, dark and system colour modes
- **Same layout.** A left sidebar lists sections and subsections, follows the scroll position and greys out finished parts. The main column has the section heading, the question with its guidance popover, the answer with inline Markdown editing, and a history button. A fixed bottom bar holds the progress bar (accepted solid, drafted striped), the RISK-HUNT3R readiness breakdown, Save, and Next unaccepted
- **Enhancement 1, evidence.** Under each answer, every quotation is shown highlighted in its surrounding text, with the source name and a badge for the check result
- **Enhancement 2, decisions.** The single Accepted tick becomes accept, edit or reject, with an optional comment. A rejected answer is marked not in sources. Text the reviewer writes without a document behind it is saved as the reviewer's own statement and carries a badge saying so
- **Enhancement 3, attention filter.** Beside Next unaccepted, a filter shows only answers that are unverified, not found or empty
- **Enhancement 4, provenance line.** Each answer shows what drafted it and when, and who reviewed it. The reviewer enters name and ORCID once, in the header
- Saving records a review activity. An edited answer becomes a revision attributed to the reviewer
- Local route: the `review_draft` tool returns a link to the page, served on the researcher's machine with a one-time token. Where an app supports URL-mode elicitation, the page is opened that way
- Standalone route: the same file, opened from the project site or from disk, loads a draft file and saves it back. This is how a colleague signs off, and how drafts from the hosted and paste routes are reviewed
- The editor decides and edits only. Every check runs in the core when the draft is saved or next checked
- Later: render the same page inside the chat through MCP Apps, once it is confirmed that the save action can be hidden from the model

**Done when:** a browser test accepts, edits and rejects answers on the synthetic draft, the saved file passes the check, and no MCP tool can produce a reviewed answer.

### M9 Release pipeline

**Goal:** one git tag publishes everything.

- `release.yml` on tags `v*`: build, publish both packages to PyPI with the same version by trusted publishing, then publish `server.json` to the MCP Registry with `mcp-publisher` and GitHub OIDC
- `server.json` with the PyPI package entry, and `<!-- mcp-name: io.github.<owner>/toxtempassistant-mcp -->` in the README
- `canary.yml`: a weekly test run against the newest dependency versions
- The Zenodo and GitHub integration archives each release under a software DOI, with metadata from `CITATION.cff`

**Done when:** a release-candidate tag publishes to TestPyPI, and `uvx toxtempassistant-mcp --help` works on clean Windows and macOS runners.

**Needs first:** the repository owner decided, and the PyPI project and trusted publisher set up.

### M10 Install per app

**Goal:** a tested install path for each app in the table.

- `docs/install/`: one snippet per app, generated from a single source so they cannot drift. Two shapes cover most apps: the `mcpServers` form (Claude Desktop, Cursor, LM Studio, Gemini CLI) and the VS Code form
- One-click links where an app offers them, such as the "Add to LM Studio" link. Check each app's current documentation for the link format
- Claude Desktop bundle: `mcpb/manifest.json` with server type `uv`, a folder picker for the working folder and a protected field for the Zenodo token. `release.yml` packs it, attaches it to the GitHub release and adds it to `server.json` with its `fileSha256`
- CI parses every snippet and starts the server from it

**Done when:** manual installs succeed in at least three apps from different providers, and the page records app, version, model and date for each.

### M11 Docs

**Goal:** a researcher gets from nothing to a first verified answer without help.

- `docs/index.md` on GitHub Pages: what it is, the three routes, steps per app, a sample SOP with expected output, what data goes where, a note for administrators, the tested-with list, and how to cite
- `MAINTAINING.md`: a new template version, a dependency bump, a release. Each in ten lines or fewer
- README cut down to install plus a link to the page

**Done when:** the page builds in CI, and someone who has not seen the project completes route A from the page alone.

### M12 Hosted profile

**Goal:** route B, once an operator is named.

- `Dockerfile` running `toxtempassistant-mcp --http`: one `/mcp` endpoint, a health check, a request size limit, a rate limit, and no logging of request bodies
- No sign-in and no stored state, so any instance can be restarted or replaced
- `server.json` gains a remote entry. Check the registry documentation for its format

**Done when:** the container passes the flow test over HTTP, and connects by URL in two chat apps from different providers.

### M13 Web app bridge

**Goal:** connect the ToxTempAssistant database to the same tools without sharing state.

- Built in the ToxTempAssistant repository, not this one
- Export a stored ToxTemp as `toxtempassistant-draft/1` JSON, and import one
- Deposit from the web app through the same `toxtempassistant_core` deposit function, with the researcher signing in to Zenodo. Check whether Zenodo's OAuth applications cover this. The fallback is a crate download plus an upload link with the community preselected
- Once a ToxTemp is deposited, the database stores its DOI as the record's ID
- A one-off command that exports every stored ToxTemp, for backup and migration
- Later, the web app imports the `toxtempassistant_core` package for the template too, so question text has one source
* For each ToxTemp the database stores the concept DOI and the list of version DOIs
- The mapping is direct, because the web app already records it: `accepted` becomes reviewed, `llm_abstained` becomes not in sources, an answer's linked files become its sources, and the answer history becomes the revision lineage
- Check what `answer_documents` holds. If it names documents but stores no passages, existing records export with sources and without quotations, marked unverified

**Done when:** a stored ToxTemp survives export and re-import unchanged, and an exported one passes `toxtempassistant-mcp check`.

## Modules: after the first release

Four add-ons. They add no tools, and files written by the first release stay valid.

### M14 Example ToxTemps

**Goal:** show the model the expected level of detail without letting it borrow facts.

- `data/examples/`: two or three complete ToxTemps in the same JSON-LD format, each with its licence and source recorded
- `get_template` gains a flag that adds one short example answer per question
- A lab can put its own earlier ToxTemps in an `examples/` folder inside the working folder. Those are used before the bundled ones
- The tool text says examples show style and depth only. The quote rule enforces it, because an answer still needs a verbatim quote from the researcher's own sources
- `generatedBy` records which examples were shown, so runs with and without examples stay comparable
- Later: draw examples from accepted records in the Zenodo community, by question ID

**Done when:** the bundled examples pass the structural check, and a test shows that an answer copied from an example fails the quote check.

### M15 Controlled fields

**Goal:** make key facts queryable across ToxTemps, next to the free text.

- `data/controlled_fields.json`: one entry per field with its question, label, value kind and rule. Adding a field is a data change, not a code change
- Three value kinds: an ontology term checked by prefix and pattern, a number with a unit, and a fixed list
- In the JSON-LD a term is a schema.org `DefinedTerm` and a measurement a `PropertyValue`, attached to the answer. The SHACL shapes are generated from the data file
- `get_template` returns the fields for each question, and `save_answers` accepts them as flat key and value pairs
- Fields are optional and need a quote like any answer. A ToxTemp without them stays valid
- The server checks format only and looks nothing up. The assistant finds terms with an ontology tool running beside it
- Start with five or six where the ontology is settled: cell line, species, tissue, cell type, assay type, chemical identifier

**Done when:** each value kind has passing and failing tests, and a draft from the first release with no fields still validates.

### M16 Crosswalks

**Goal:** relate questions across template versions and across templates, as data.

- `data/crosswalks/`: one file per pair of templates. Each row links two question IDs with a relation: same, narrower, broader, or evidence for
- First crosswalk: ToxTemp questions to ReadED criteria. Next: ToxTemp 2019 to its revision, when one exists
- `toxtempassistant-mcp migrate <draft> --to <template>` pre-fills a new template from an existing record and lists the gaps. Answers carry over with their evidence unchanged
- A crosswalk is a claim by named people, which makes it the natural first nanopublication

**Done when:** a ToxTemp record migrates to a second template, and every carried-over answer is still linked to its quotes.

### M17 Specification and profile

**Goal:** make a second implementation possible.

- `spec/`: the record format written down in a few pages: the context, the project terms, the valid shapes and the versioning rule
- An RO-Crate profile for the crate, built on RO-Crate 1.3. A ToxTemp crate is its own Zenodo record and is not nested in a dataset crate: a vitro-crate cites the ToxTemp's version DOI from its step LabProtocol, and the platform joins dataset and method on that DOI
- A conformance suite of valid and invalid example records that any implementation can run
- Versioning rule: within a major version, additions only. A published context is never edited, and a term never changes meaning

**Done when:** the SHACL shapes and the suite agree on every example, and the profile is published at a permanent address.

## Human track

These tasks are not for Claude Code. Each one blocks the named module and nothing else.

| Task | Blocks |
| :---- | :---- |
| Decide the repository owner, create the repository, add a second maintainer | M0, M9 |
| Clone ToxTempAssistant locally and point Claude Code at the template source | M1 |
| Check the generated template JSON against the published template and its erratum | M2 |
| Create a Zenodo sandbox token for the manual test, later a production token | M7 |
| Run the server in apps from at least two providers, one with a local model | M8, M10 |
| Check the licence of the question and guidance text, on the ALTEX article page and its supplement | Public release, M9 |
| Set up the PyPI project and trusted publisher, and switch on the Zenodo integration for the repository | M9 |
| Name an operator and a domain for the hosted route | M12 |
| Confirm what the database holds, and agree the bridge with the web app's developer | M13 |
| Agree identifiers and signing with the ToxTemp authors and BfR | The `iri` values and any nanopublication export |
| Create the ToxTempAssistant community on Zenodo, name two curators, set the review policy, and tell BfR | The community field in deposits |
| Run a first-use test with three toxicologists who have not used MCP | Promoting it |
| Rerun the paper's positive and negative control set through the MCP route | Quoting any performance figure |
| Register a w3id namespace for the format's JSON-LD context and its two terms | M2, for the published address. Development can start with the packaged copy |
| Pick two or three example ToxTemps you have the right to redistribute | M14 |
| Choose the first controlled fields, the question each belongs to, and its ontology | M15 |
| Agree the ToxTemp to ReadED crosswalk with the ReadED developers | M16 |

### Getting it listed

| Index | What it needs | Produced by |
| :---- | :---- | :---- |
| PyPI | The `toxtempassistant-mcp` package | M9, on every tag |
| MCP Registry | `server.json`, the `mcp-name` line in the README, `mcp-publisher` with GitHub OIDC | M9, on every tag |
| GitHub | Topics `mcp-server`, `model-context-protocol`, `toxicology`, `new-approach-methodologies`, `fair-data`, `ro-crate` | M0 |
| Zenodo, for the software | The GitHub integration switched on, and `CITATION.cff` | M9, a DOI per release |
| bio.tools | An entry with description, homepage, licence, DOI and the EDAM topic for toxicology | By hand, after the first release |
| Research Software Directory | A page linking repository, DOI and paper | By hand |
| VHP4Safety service catalogue | An entry in the catalogue's own format | By hand |
| Provider connector directories | A review by each provider. Only worth it once route B runs | Later |

## Open decisions

1. **Repository owner.** A personal account or an organisation. Decide before M9.
2. **Code licence.** ToxTempAssistant is AGPL-3.0. Matching it lets code and markup move between the repositories freely. A permissive licence for the core would be easier for companies to adopt, but then nothing can be copied from the web app without every contributor's agreement.
3. **Template base.** The 2019 paper with its erratum, or a later revision. BfR's answer decides.
4. **FastMCP or the official MCP Python SDK.** FastMCP is quicker to write and shipped two major versions in 2026\. The thin wrapper keeps the choice to one file, so decide at M8.
5. **Minimum quote length.** 20 characters is a starting value. Tune it on real SOPs.
6. **Zenodo record type and default licence** for deposited ToxTemps, and the community's review policy.
7. **Hosted route operator.** Without one, researchers whose only assistant is ChatGPT, Le Chat or Microsoft 365 Copilot are left with the paste route.
8. **Database contents.** The bridge design assumes accounts, documents and stored answers. Whether to retire the database is decided after M13, not before.
9. **LabProtocol in the crate.** The document is typed `LabProtocol` in `toxtemp.jsonld`, but in `ro-crate-metadata.json` the same node is only a `File`. Decide before M6 whether the crate entity also carries `LabProtocol`, so an importer that reads only the crate metadata sees a method.

## Sources

- [Claude: add a connector that isn't in the directory](https://claude.com/docs/connectors/custom/add-unlisted.md)
- [OpenAI: ChatGPT developer mode and custom MCP servers](https://developers.openai.com/api/docs/guides/developer-mode.md)
- [Mistral: MCP connectors](https://docs.mistral.ai/le-chat/knowledge-integrations/connectors/mcp-connectors)
- [Microsoft 365 Copilot: custom federated connectors](https://learn.microsoft.com/microsoft-365/copilot/connectors/set-up-custom-Federated-connectors)
- [VS Code: add and manage MCP servers](https://code.visualstudio.com/docs/agent-customization/mcp-servers.md)
- [LM Studio: MCP](https://lmstudio.ai/docs/app/mcp)
- [Gemini CLI: MCP servers](https://www.geminicli.com/docs/tools/mcp-server)
- [MCP Registry: supported package types](https://modelcontextprotocol.io/registry/package-types.md)
- [MCP Bundles (MCPB)](https://github.com/modelcontextprotocol/mcpb)
- [FastMCP release notes](https://gofastmcp.com/docs/updates.md)
- [InvenioRDM REST API: drafts and records](https://inveniordm.docs.cern.ch/reference/rest_api_drafts_records), the API Zenodo runs on
- [ToxTempAssistant paper, Zenodo record](https://zenodo.org/records/18100558)
* [Zenodo help: submit for review](https://help.zenodo.org/docs/share/submit-for-review)
* [Zenodo help: community review policy](https://help.zenodo.org/docs/communities/manage-community-settings/review-policy/)
- [schema.org: sha256](https://schema.org/sha256)
- [Dublin Core terms: conformsTo](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/conformsTo/)
* [W3C PROV-O](https://www.w3.org/ns/prov-o)
* [W3C: text quote selectors from the Web Annotation Data Model](https://w3c.github.io/wpub-ann)
- [Zenodo help: about records](https://help.zenodo.org/docs/deposit/about-records)
- [Zenodo: DOI versioning](https://zenodo.org/help/versioning)
* [RO-Crate 1.3 specification](https://www.researchobject.org/ro-crate/specification/1.3/index.html)
* [Process Run Crate profile](https://w3id.org/ro/wfrun/process/0.4)
* [Leo et al. 2024, Recording provenance of workflow runs with RO-Crate, PLOS ONE](https://doi.org/10.1371/journal.pone.0309210)
* [TIB AIssistant: RO-Crate export of AI-generated content (arXiv 2512.16442)](https://arxiv.org/abs/2512.16442)
* [Inspectable AI for Science: generative AI governance with research objects (arXiv 2604.11261)](https://arxiv.org/abs/2604.11261)
