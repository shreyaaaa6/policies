"""Local review workflow: load findings, render diffs, record audit trail, apply edits."""

from __future__ import annotations

import difflib
import json
from pathlib import Path

from ripple.schema import Finding


def load_findings(path: Path = Path("findings.json")) -> list[Finding]:
    """Load findings from a JSON file."""
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Finding(**item) for item in raw]


def save_findings(findings: list[Finding], path: Path = Path("findings.json")) -> None:
    """Persist findings back to JSON."""
    path.write_text(
        json.dumps([f.model_dump() for f in findings], indent=2),
        encoding="utf-8",
    )


def format_diff(finding: Finding) -> str:
    """Return a unified diff string between affected_claim and proposed_edit."""
    old_lines = [finding.affected_claim] if finding.affected_claim else []
    new_lines = [finding.proposed_edit] if finding.proposed_edit else []
    diff = difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile=f"a/{finding.file}:{finding.line}",
        tofile=f"b/{finding.file}:{finding.line}",
        lineterm="",
    )
    return "\n".join(diff)
