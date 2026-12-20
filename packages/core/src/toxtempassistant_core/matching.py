"""Rank local ISA titles. Scores are for display, never identity decisions."""

import re
from difflib import SequenceMatcher

from .draft import normalize
from .problems import Problem

LEVELS = ("investigation", "study", "assay")


def key(text: str) -> str:
    return " ".join(text.lower().split())


def similarity(query: str, title: str) -> tuple[int, str]:
    if not query.strip():
        return 0, "browse"
    if key(query) == key(title):
        return 100, "exact"
    a, b = normalize(query), normalize(title)
    left, right = re.findall(r"\w+", a), re.findall(r"\w+", b)

    def ratio(x: str, y: str) -> float:
        return SequenceMatcher(None, x, y, autojunk=False).ratio() if x and y else 0

    score = max(
        ratio(a, b),
        ratio("".join(left), "".join(right)),
        ratio(" ".join(sorted(left)), " ".join(sorted(right))),
    )
    reason = "similar title" if score >= 0.75 else "weak match"
    for short, words in ((a, right), (b, left)):
        if len(words) >= 2 and short == "".join(word[0] for word in words):
            score, reason = max(score, 0.85), "possible acronym"
    if re.findall(r"\d+", a) != re.findall(r"\d+", b):
        reason = "different numbers or versions"
    return min(99, round(100 * score)), reason


def search(records: list[dict], level: str, query: str, parent_id: str = "") -> dict:
    if (
        level not in LEVELS
        or (level == "investigation") != (not parent_id)
        or len(query) > 255
    ):
        raise Problem(
            "invalid_search",
            "Invalid ISA search scope or title.",
            "Use investigation without parent_id, study with an investigation ID, or assay with a study ID. Limit query to 255 characters.",
        )
    candidates: dict[str, dict] = {}
    for record in records:
        isa = record.get("isa")
        if not isa or (
            parent_id and isa[LEVELS[LEVELS.index(level) - 1]]["id"] != parent_id
        ):
            continue
        item = isa[level]
        if level != "assay" and item["id"] in candidates:
            candidates[item["id"]]["assays"] += 1
            continue
        score, reason = similarity(query, item["title"])
        match = {**item, "similarity": score, "reason": reason}
        if level == "assay":
            match["draft_id"] = record["draft_id"]
        else:
            match["assays"] = 1
        candidates[record["draft_id"] if level == "assay" else item["id"]] = match
    if parent_id and not candidates:
        raise Problem(
            "unknown_parent",
            "No such local parent.",
            "Use search_isa to find a local parent ID, not an online ID.",
        )
    matches = sorted(
        candidates.values(), key=lambda m: (-m["similarity"], key(m["title"]), m["id"])
    )
    exact = [m for m in matches if m["reason"] == "exact"]
    clear = exact[0]["id"] if len(exact) == 1 else ""
    return {
        "scope": "local",
        "level": level,
        "parent_id": parent_id,
        "matches": matches,
        "clear_id": clear,
        "requires_user": bool(matches and not clear),
        "next": "Show all candidates, including weak ones. Ask before selecting any ID except clear_id. Never infer identity from similarity.",
    }
