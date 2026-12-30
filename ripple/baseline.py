"""Keyword search baseline for comparing against Ripple's semantic + code engine."""

from __future__ import annotations

import re
from pathlib import Path

from ripple.eval import PredictedFlag

_STOPWORDS = frozenset(
    {
        "to",
        "from",
        "the",
        "and",
        "or",
        "for",
        "of",
        "in",
        "on",
        "a",
        "an",
        "per",
        "call",
        "threshold",
    }
)
_WORD_RE = re.compile(r"[a-z]{2,}")
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def _extract_terms(change: str) -> tuple[set[str], set[str]]:
    lowered = change.lower()
    words = {w for w in _WORD_RE.findall(lowered) if w not in _STOPWORDS}
    nums = set(_NUM_RE.findall(lowered))
    return words, nums


def search_change_keywords(docs_root: Path, change: str) -> list[PredictedFlag]:
    """Flag non-policy lines that match topic keywords and numbers from a change description."""
    words, nums = _extract_terms(change)
    flags: list[PredictedFlag] = []

    for path in sorted(docs_root.rglob("*.md")):
        rel = path.resolve().relative_to(docs_root.resolve()).as_posix()
        if rel.startswith("policies/"):
            continue
        for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            lowered = line.lower()
            word_hits = sum(1 for w in words if w in lowered)
            num_hits = sum(1 for n in nums if re.search(rf"\b{re.escape(n)}\b", lowered))
            if (word_hits >= 1 and num_hits >= 1) or word_hits >= 2:
                flags.append(
                    PredictedFlag(
                        file=rel,
                        line=idx,
                        change=change,
                        reason=f"keyword baseline: {word_hits} words, {num_hits} numbers",
                    )
                )
    return flags


def run_keyword_baseline(docs_root: Path, changes: list[str]) -> list[PredictedFlag]:
    """Run keyword search baseline for each unique policy change."""
    seen: set[str] = set()
    flags: list[PredictedFlag] = []
    for ch in changes:
        if ch in seen:
            continue
        seen.add(ch)
        flags.extend(search_change_keywords(docs_root, ch))
    return flags
