"""Minimal single-line patch drafting for Ripple findings."""

from __future__ import annotations

import re
from pathlib import Path

from ripple.compare import extract_quantities, normalize_paraphrases
from ripple.llm import LLMClient
from ripple.schema import Finding

_MISMATCH_RE = re.compile(r"(\w+)\s+mismatch:\s+doc has '([^']+)', policy is '([^']+)'")
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")

_WORD_VALUE_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("duration", "a month", re.compile(r"\ba\s+month\b", re.IGNORECASE)),
    ("duration", "three months", re.compile(r"\bthree\s+months\b", re.IGNORECASE)),
    ("duration", "three-week", re.compile(r"\bthree-week\b", re.IGNORECASE)),
    ("seats", "5", re.compile(r"\bfive\b", re.IGNORECASE)),
    ("seats", "10", re.compile(r"\bten\b", re.IGNORECASE)),
]


def _format_number(val: float) -> str:
    return str(int(val)) if val.is_integer() else f"{val:g}"


def _match_hyphen_style(old_span: str, new_raw: str) -> str:
    """Preserve hyphenated adjective style like '30-day' -> '14-day'."""
    if "-" in old_span and " " in new_raw:
        num, unit = new_raw.split(" ", maxsplit=1)
        if unit.endswith("s") and old_span.lower().endswith(("day", "hour", "week", "month")):
            unit = unit[:-1]
        return f"{num}-{unit}"
    return new_raw


def _unit_family(text: str, category: str) -> str:
    """Return canonical surface unit family so equivalent units keep original wording."""
    t = text.lower()
    if category == "rate":
        return "per_minute"
    if category == "duration":
        for unit in ("minute", "min", "hour", "hr", "day", "week", "month"):
            if unit in t:
                return {"min": "minute", "hr": "hour"}.get(unit, unit)
    if category == "storage":
        for unit in ("mb", "gb", "tb"):
            if unit in t:
                return unit
    return category


def draft_minimal_edit(
    *,
    old_line: str,
    reason: str,
    changed_claim: str,
    llm: LLMClient | None = None,
) -> str:
    """Draft a minimal replacement for old_line using the value's exact wording in old_line."""
    m = _MISMATCH_RE.search(reason)
    if m:
        category, old_raw, new_raw = m.group(1), m.group(2), m.group(3)
        num_match = _NUM_RE.search(new_raw)
        new_num = num_match.group(0) if num_match else None
        new_family = _unit_family(new_raw, category)

        # 1. Look for a matching literal quantity in old_line (preserving exact surface wording)
        line_qtys = extract_quantities(old_line)
        old_qtys = extract_quantities(normalize_paraphrases(old_raw))
        target_val = old_qtys[0].value if old_qtys else None

        for lq in line_qtys:
            if lq.category != category:
                continue
            if target_val is not None and abs(lq.value - target_val) > 1e-6:
                continue

            old_span = lq.raw
            old_family = _unit_family(old_span, category)
            if old_family == new_family and new_num is not None:
                # Same unit: replace ONLY the number inside old_span
                new_span = _NUM_RE.sub(new_num, old_span, count=1)
                return old_line.replace(old_span, new_span, 1)

            # Unit changed (e.g. '1 hour' -> '30 minutes'): replace the whole quantity
            return old_line.replace(old_span, _match_hyphen_style(old_span, new_raw), 1)

        # 2. Handle numbers written as words (e.g. 'five', 'a month', 'three months', 'three-week')
        for pat_cat, pat_key, pattern in _WORD_VALUE_PATTERNS:
            if pat_cat != category:
                continue
            match = pattern.search(old_line)
            if not match:
                continue
            matched_text = match.group(0)
            old_family = _unit_family(matched_text, category)
            if old_family == new_family and new_num is not None:
                # Same unit/seats (e.g. 'teams of five or more' -> 'teams of 10 or more')
                return old_line[: match.start()] + new_num + old_line[match.end() :]
            # Unit changed (e.g. 'a month' -> '14 days', 'three-week' -> '14-day')
            replacement = _match_hyphen_style(matched_text, new_raw)
            return old_line[: match.start()] + replacement + old_line[match.end() :]

    if llm is not None:
        system_prompt = (
            "Rewrite ONLY the single documentation line below to match the updated policy. "
            "Preserve Markdown formatting and tone. Return only the rewritten line."
        )
        user_prompt = f"Policy: {changed_claim}\nReason: {reason}\nLine: {old_line}"
        rewritten = llm.complete(system_prompt, user_prompt).strip()
        if rewritten:
            return rewritten

    return old_line


def attach_proposed_edits(
    findings: list[Finding],
    *,
    docs_root: Path = Path("data/docs"),
    llm: LLMClient | None = None,
) -> list[Finding]:
    """Populate proposed_edit for each Finding by reading its exact source line."""
    updated: list[Finding] = []
    for f in findings:
        target = docs_root / f.file
        old_line = f.affected_claim
        if target.exists():
            lines = target.read_text(encoding="utf-8").splitlines()
            if 1 <= f.line <= len(lines):
                old_line = lines[f.line - 1]
        if f.reason.startswith("Check manually") or "ambiguous" in f.reason.lower():
            updated.append(f.model_copy(update={"affected_claim": old_line, "proposed_edit": ""}))
            continue
        edit = draft_minimal_edit(
            old_line=old_line,
            reason=f.reason,
            changed_claim=f.changed_claim,
            llm=llm,
        )
        updated.append(f.model_copy(update={"affected_claim": old_line, "proposed_edit": edit}))
    return updated
