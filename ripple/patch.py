"""Minimal single-line patch drafting for Ripple findings."""

from __future__ import annotations

import re
from pathlib import Path

from ripple.llm import LLMClient
from ripple.schema import Finding

_MISMATCH_RE = re.compile(r"doc has '([^']+)', policy is '([^']+)'")


def _match_hyphen_style(old_raw: str, new_raw: str) -> str:
    """Preserve hyphenated adjective style like '30-day' -> '14-day'."""
    if "-" in old_raw and " " in new_raw:
        num, unit = new_raw.split(" ", maxsplit=1)
        if unit.endswith("s") and old_raw.lower().endswith(("day", "hour", "week", "month")):
            unit = unit[:-1]
        return f"{num}-{unit}"
    return new_raw


def draft_minimal_edit(
    *,
    old_line: str,
    reason: str,
    changed_claim: str,
    llm: LLMClient | None = None,
) -> str:
    """Draft a minimal replacement for old_line that resolves the detected mismatch."""
    m = _MISMATCH_RE.search(reason)
    if m:
        old_raw, new_raw = m.group(1), m.group(2)
        styled_new = _match_hyphen_style(old_raw, new_raw)
        if old_raw in old_line:
            return old_line.replace(old_raw, styled_new, 1)

        # Handle common paraphrases deterministically when offline
        paraphrase_map = {
            "1 month": new_raw,
            "3 months": new_raw,
            "3-week": _match_hyphen_style("3-week", new_raw),
        }
        for key, replacement in paraphrase_map.items():
            if old_raw.lower() == key:
                for phrase in ("a month", "three months", "three-week"):
                    if phrase in old_line.lower():
                        return re.sub(re.escape(phrase), replacement, old_line, count=1, flags=re.IGNORECASE)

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
        if "ambiguous" in f.reason.lower():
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
