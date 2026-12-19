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


def initialize(
    root: Path, title: str, names: list[str], remote: dict | None = None
) -> None:
    """Bind this folder to one snapshot. Never silently connect an existing draft."""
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
    }
    fd = os.open(root / ".tta.json", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as f:
        json.dump(state, f)


def load(root: Path) -> dict:
    """Read one initialized directory."""
    return json.loads((root / ".tta.json").read_text(encoding="utf8"))


def registered(root: Path, state: dict, name: str) -> str:
    """Return source text only while the registered fingerprint matches."""
    if name not in state["sources"]:
        raise ValueError("Not a registered source")
    digest, text = source(root, name)
    if digest != state["sources"][name]:
        raise ValueError("Source changed since registration")
    return text


def verify(root: Path, state: dict, answer: dict) -> None:
    """Require either explicit abstention or a matching local quotation."""
    if answer["status"] == "not_in_sources":
        if any(answer[k] for k in ("text", "source", "quote")):
            raise ValueError("Abstentions must have empty text and evidence")
        return
    quote = normalize(answer["quote"])
    if (
        not answer["text"].strip()
        or len(quote) < 20
        or quote not in normalize(registered(root, state, answer["source"]))
    ):
        raise ValueError("Supply text and a matching quote of at least 20 characters")


def report(root: Path, state: dict) -> dict:
    """Separate missing answers from locally unverifiable and invalid ones."""
    invalid = []
    for key, answer in state["answers"].items():
        try:
            verify(root, state, answer)
        except (ValueError, OSError):
            invalid.append(key)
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
    return {"missing": missing, "invalid": invalid, "unverified": unverified}


def review(root: Path) -> None:
    """Review locally without granting MCP tools a human decision operation."""
    state = load(root)
    for q in state["questions"]:
        key = q["id"]
        answer = state["answers"].get(key)
        if not answer:
            continue
        verify(root, state, answer)
        sys.stdout.write(
            json.dumps({"question": q["text"], "proposal": answer}, indent=2) + "\n"
        )
        decision = input(
            "accept locally, reject proposal, or skip [accept/reject/skip]: "
        )
        if decision == "accept":
            answer["reviewed"] = datetime.now(UTC).isoformat()
        elif decision == "reject":
            del state["answers"][key]
        else:
            continue
        write(root / ".tta.json", json.dumps(state))


def export(root: Path, state: dict) -> None:
    """Produce local human and machine-readable exports, excluding connection state."""
    parts = []
    lines = ["# " + state["title"]]
    existing = (state["remote"] or {}).get("answers", {})
    if report(root, state)["invalid"]:
        raise ValueError("Resolve invalid evidence before exporting")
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
    write(root / "toxtemp.jsonld", json.dumps(doc, indent=2, ensure_ascii=False))
    write(root / "toxtemp.md", "\n\n".join(lines))
