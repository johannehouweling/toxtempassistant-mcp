"""File-backed draft and source checks. No network or model dependencies."""

import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from uuid import uuid4

from .problems import Problem


def template() -> list[dict]:
    """Load the bundled v1 questionnaire, including nested abstract questions."""
    seed = files("toxtempassistant_core").joinpath("data/toxtemp_v1.json")
    questions = []
    for section in json.loads(seed.read_text(encoding="utf8"))["sections"]:
        for sub in section["subsections"]:
            base = sub["title"].split()[0]
            for n, q in enumerate([sub, *sub.get("subquestions", [])]):
                questions.append(
                    {
                        "id": f"{base}.{n}" if n else base,
                        "section": section["title"].split(".")[0],
                        "heading": section["title"],
                        "title": sub["title"],
                        "text": q["question"],
                        "guidance": sub.get("guidance", ""),
                        "round": q.get("answering_round", 1),
                        "context": q.get("subsections_for_context_title", ""),
                    }
                )
    return questions


def write(path: Path, data: str) -> None:
    """Replace a single file atomically with private permissions."""
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf8"
    ) as f:
        f.write(data)
    os.replace(f.name, path)


def source(root: Path, name: str) -> tuple[str, str]:
    """Read bytes once, rejecting links and paths outside the assay directory."""
    path = root / name
    if path.is_symlink() or path.name != name or not path.is_file():
        raise ValueError("Expected a regular source file in the assay folder")
    raw = path.read_bytes()
    return hashlib.sha256(raw).hexdigest(), extract(path.suffix.lower(), raw)


def add_sources(root: Path, paths: list[Path]) -> list[str]:
    """Register researcher-selected files by reference. Commit the batch only on success."""
    state = load(root)
    locations = state.setdefault("source_paths", {})
    added = []
    for selected in paths:
        if selected.is_symlink() or not selected.is_file():
            raise Problem(
                "invalid_selection",
                "Selection includes a link or missing file. No sources were added.",
                "Ask the researcher to select regular files directly.",
                user=True,
            )
        path = selected.resolve(strict=True)
        if str(path) in locations.values():
            continue
        if path in (root / "toxtemp.md", root / "toxtemp.jsonld"):
            raise Problem(
                "own_export",
                "A draft cannot cite its own export. No sources were added.",
                "Ask for the original supporting documents instead.",
                user=True,
            )
        alias = path.name
        count = 1
        while alias in state["sources"]:
            count += 1
            alias = f"{path.stem} ({count}){path.suffix}"
        try:
            digest, _ = source(path.parent, path.name)
        except Exception as error:
            raise Problem(
                "unreadable_document",
                f"Document {paths.index(selected) + 1} could not be opened. No sources were added.",
                "Ask the researcher to retry with readable, unencrypted PDF, DOCX, UTF-8 TXT or Markdown files.",
                user=True,
            ) from error
        locations[alias] = str(path)
        state["sources"][alias] = digest
        added.append(alias)
    if added:
        write(root / ".tta.json", json.dumps(state))
    return added


def remove_source(root: Path, name: str) -> None:
    """Forget an uncited source. The original document is never touched."""
    state = load(root)
    if name not in state["sources"]:
        raise unknown_source()
    if any(a["source"] == name for a in state["answers"].values()):
        raise Problem(
            "source_in_use",
            "Cannot remove a cited source.",
            "Keep it attached. Ask the researcher to review the citing proposals before removal.",
            user=True,
        )
    del state["sources"][name]
    state.get("source_paths", {}).pop(name, None)
    write(root / ".tta.json", json.dumps(state))


def unknown_source() -> Problem:
    return Problem(
        "unknown_source",
        "Not a registered source in this draft.",
        "Call get_template without section and use an exact name from sources, not a path. If empty, ask the researcher to add documents.",
    )


def source_path(root: Path, state: dict, name: str) -> Path:
    if name not in state["sources"] or Path(name).name != name:
        raise unknown_source()
    path = Path(state.get("source_paths", {}).get(name, root / name))
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise Problem(
            "source_unavailable",
            "The original source is missing or has become a link.",
            "Ask the researcher to restore the original file at its original location, then retry read_source.",
            user=True,
        )
    return path


def check_sources(root: Path) -> dict[str, str]:
    state = load(root)
    result = {}
    for name, digest in state["sources"].items():
        try:
            with source_path(root, state, name).open("rb") as f:
                same = hashlib.file_digest(f, "sha256").hexdigest() == digest
            result[name] = "available" if same else "changed"
        except (ValueError, OSError, RuntimeError):
            result[name] = "unavailable"
    return result


def extract(suffix: str, raw: bytes) -> str:
    """Extract text, without OCR, from supported documents."""
    from io import BytesIO

    if suffix in {".md", ".txt"}:
        return raw.decode("utf-8-sig")
    if suffix == ".pdf":
        from pypdf import PdfReader

        return "\n".join(p.extract_text() for p in PdfReader(BytesIO(raw)).pages)
    if suffix == ".docx":
        from docx import Document

        doc = Document(BytesIO(raw))
        return "\n".join(
            [p.text for p in doc.paragraphs]
            + [
                cell.text
                for table in doc.tables
                for row in table.rows
                for cell in row.cells
            ]
        )
    raise ValueError("Use TXT, Markdown, PDF or DOCX")


def normalize(text: str) -> str:
    """Normalize typography, line-end hyphenation and whitespace."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.sub(r"(?<=\w)-\r?\n(?=\w)", "", text).split())


def local_title(title: str) -> str:
    if not title.strip() or len(title) > 255:
        raise Problem(
            "invalid_title",
            "A title is blank or too long.",
            "Ask for non-blank investigation, study and assay titles of at most 255 characters.",
            user=True,
        )
    return title.strip()


def local_isa(
    title: str,
    investigation: str,
    study: str,
    *,
    investigation_id: str = "",
    study_id: str = "",
) -> dict:
    """Local identities are independent of titles, paths and website database IDs."""
    return {
        "assay": {"id": uuid4().hex, "title": local_title(title)},
        "investigation": {
            "id": investigation_id or uuid4().hex,
            "title": local_title(investigation),
        },
        "study": {"id": study_id or uuid4().hex, "title": local_title(study)},
    }


def valid_isa(state: dict) -> bool:
    isa = state.get("isa")
    if not isinstance(isa, dict):
        return False
    for level in ("investigation", "study", "assay"):
        item = isa.get(level)
        if not isinstance(item, dict) or set(item) != {"id", "title"}:
            return False
        title = item["title"]
        if not isinstance(title, str) or not title.strip() or len(title) > 255:
            return False
        if not isinstance(item["id"], str) or not re.fullmatch(
            r"[a-f0-9]{32}", item["id"]
        ):
            return False
    return (
        isa["assay"]["title"] == state["title"]
        and len({isa[k]["id"] for k in ("investigation", "study", "assay")}) == 3
    )


def initialize(
    root: Path,
    title: str,
    names: list[str],
    remote: dict | None = None,
    *,
    investigation: str = "",
    study: str = "",
    investigation_id: str = "",
    study_id: str = "",
) -> None:
    """Bind this folder to one snapshot. Never silently connect an existing draft."""
    isa = None
    if remote is None:
        isa = local_isa(
            title,
            investigation,
            study,
            investigation_id=investigation_id,
            study_id=study_id,
        )
        title = isa["assay"]["title"]
        if not valid_isa({"title": title, "isa": isa}):
            raise ValueError("Invalid local ISA identifiers")
    root.mkdir(parents=True, exist_ok=True)
    if "toxtemp.md" in names or any(
        (root / name).exists() for name in ("toxtemp.jsonld", "toxtemp.md")
    ):
        raise ValueError("Use a new assay folder without existing exports")
    state = {
        "title": title,
        "questions": remote["questions"] if remote else template(),
        "sources": {name: source(root, name)[0] for name in names},
        "answers": {},
        "remote": remote,
        "isa": isa,
    }
    fd = os.open(root / ".tta.json", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as f:
        json.dump(state, f)


def load(root: Path) -> dict:
    """Read one initialized directory."""
    state = json.loads((root / ".tta.json").read_text(encoding="utf8"))
    required = {"questions": list, "answers": dict, "sources": dict, "title": str}
    if (
        not isinstance(state, dict)
        or not all(isinstance(state.get(k), t) for k, t in required.items())
        or "remote" not in state
        or (state["remote"] is not None and not isinstance(state["remote"], dict))
    ):
        raise Problem(
            "damaged_draft",
            "Required draft data is missing or invalid.",
            "Stop editing. Ask the researcher to restore a known good .tta.json backup.",
            user=True,
        )
    if state["remote"] is None and not valid_isa(state):
        raise Problem(
            "invalid_isa",
            "This local draft lacks a valid investigation, study or assay.",
            "Stop editing. For a title-only preview draft, export with the earlier version. Otherwise restore a valid backup.",
            user=True,
        )
    return state


def registered(root: Path, state: dict, name: str) -> str:
    """Return source text only while the registered fingerprint matches."""
    try:
        path = source_path(root, state, name)
        raw = path.read_bytes()
    except (OSError, RuntimeError) as error:
        raise Problem(
            "source_unavailable",
            "The registered document is inaccessible.",
            "Ask the researcher to check file access or reconnect the drive before retrying.",
            user=True,
        ) from error
    if hashlib.sha256(raw).hexdigest() != state["sources"][name]:
        raise Problem(
            "source_changed",
            "Source changed since registration; existing evidence cannot be verified.",
            "Ask the researcher to restore the registered version or start a separate draft for the revision. Do not reuse old quotes.",
            user=True,
        )
    return extract(path.suffix.lower(), raw)


def verify(root: Path, state: dict, answer: dict) -> None:
    """Require either explicit abstention or a matching local quotation."""
    if answer["status"] == "not_in_sources":
        if any(answer[k] for k in ("text", "source", "quote")):
            raise Problem(
                "invalid_abstention",
                "An abstention cannot contain answer text or evidence.",
                "For abstain=true omit text, source and quote. Otherwise set abstain=false and supply all three.",
            )
        return
    if not answer["text"].strip():
        raise Problem(
            "missing_text",
            "A draft answer needs non-empty text.",
            "Supply text with a supporting quote, or abstain only if the sources do not contain an answer.",
        )
    if not answer["source"]:
        raise Problem(
            "missing_source",
            "No evidence source supplied.",
            "Call get_template without section, choose a registered source, then use read_source to obtain the exact quote.",
        )
    quote = normalize(answer["quote"])
    if len(quote) < 20:
        raise Problem(
            "quote_too_short",
            f"The normalized quote is {len(quote)} characters; at least 20 are required.",
            "Use read_source to copy a longer verbatim passage including surrounding words.",
        )
    if quote not in normalize(registered(root, state, answer["source"])):
        raise Problem(
            "quote_not_found",
            "The quote was not found in the selected document.",
            "Check the source alias and use read_source to copy one contiguous passage exactly. Do not paraphrase or invent a quote.",
        )


def report(root: Path, state: dict) -> dict:
    """Separate missing answers from locally unverifiable and invalid ones."""
    findings = {}
    for key, answer in state["answers"].items():
        try:
            verify(root, state, answer)
        except Problem as exc:
            findings[key] = {
                "code": exc.code,
                "message": exc.message,
                "next": exc.next_step,
                "requires_user": exc.user,
            }
    existing = (state["remote"] or {}).get("answers", {})
    unverified = [
        k
        for k, a in existing.items()
        if k not in state["answers"] and (a["text"] or a["abstained"])
    ]
    missing = [
        q["id"]
        for q in state["questions"]
        if q["id"] not in state["answers"] and q["id"] not in unverified
    ]
    return {
        "missing": missing,
        "invalid": list(findings),
        "findings": findings,
        "unverified": unverified,
    }


def decide(root: Path, key: str, shown: dict, decision: str) -> None:
    """Record a human decision only if the displayed proposal is still current."""
    state = load(root)
    answer = state["answers"].get(key)
    if not answer or answer != shown:
        raise ValueError("The proposal changed. Reopen the draft to review it.")
    if decision == "accept":
        verify(root, state, answer)
        answer["reviewed"] = datetime.now(UTC).isoformat()
    elif decision == "reject":
        del state["answers"][key]
    else:
        return
    write(root / ".tta.json", json.dumps(state))


def review(root: Path) -> None:
    """Review locally without granting MCP tools a human decision operation."""
    state = load(root)
    for q in state["questions"]:
        key = q["id"]
        answer = state["answers"].get(key)
        if not answer:
            continue
        sys.stdout.write(
            json.dumps({"question": q["text"], "proposal": answer}, indent=2) + "\n"
        )
        decision = input(
            "accept locally, reject proposal, or skip [accept/reject/skip]: "
        )
        decide(root, key, answer, decision)


def export(root: Path, state: dict, *, destination: Path | None = None) -> None:
    """Produce local human and machine-readable exports, excluding connection state."""
    parts = []
    lines = ["# " + state["title"]]
    existing = (state["remote"] or {}).get("answers", {})
    invalid = report(root, state)["invalid"]
    if invalid:
        raise Problem(
            "invalid_evidence",
            f"Export blocked: {len(invalid)} answer(s) failed evidence checks.",
            "Call check_draft to identify affected questions. Resolve each evidence problem before exporting again.",
        )
    for q in state["questions"]:
        key = q["id"]
        part = {"@type": "Question", "identifier": key, "text": q["text"]}
        parts.append(part)
        lines.append(f"## {key} {q['text']}")
        answer = state["answers"].get(key)
        if answer:
            status = answer["status"]
            if answer.get("reviewed"):
                status += " (reviewed locally)"
            text = answer["text"]
        elif key in existing:
            old = existing[key]
            status = "not_in_sources" if old["abstained"] else "imported"
            status += " (unverified)"
            text = old["text"]
        else:
            lines.append("Unanswered")
            continue
        item = {"@type": "Answer", "text": text, "creativeWorkStatus": status}
        part["acceptedAnswer"] = item
        lines.append(f"[{status}] {text}")
        if answer and answer["source"]:
            name = answer["source"]
            item["citation"] = {
                "@type": "Quotation",
                "text": answer["quote"],
                "isBasedOn": {
                    "@type": "MediaObject",
                    "name": name,
                    "sha256": state["sources"][name],
                },
            }
            lines.append(f"> {answer['quote']} — {name} (matched locally)")
    doc = {
        "@context": "https://schema.org",
        "@type": "CreativeWork",
        "name": state["title"],
        "hasPart": parts,
    }
    if state["remote"] is None:
        isa = state["isa"]
        lines[1:1] = [
            f"Investigation: {isa['investigation']['title']}",
            f"Study: {isa['study']['title']}",
        ]
        node = doc
        for level in ("assay", "study", "investigation"):
            if level != "assay":
                parent = {"@type": "CreativeWork", "name": isa[level]["title"]}
                node["isPartOf"] = parent
                node = parent
            node["identifier"] = isa[level]["id"]
    output = destination or root
    write(output / "toxtemp.jsonld", json.dumps(doc, indent=2, ensure_ascii=False))
    write(output / "toxtemp.md", "\n\n".join(lines))
