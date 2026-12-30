"""Local review workflow: load findings, render diffs, record audit trail, apply edits."""

from __future__ import annotations

import difflib
import json
from datetime import datetime, timezone
from pathlib import Path

from ripple.schema import AuditRecord, Finding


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


def append_audit_record(
    record: AuditRecord,
    audit_path: Path = Path("audit_log.jsonl"),
) -> None:
    """Append an AuditRecord as a single JSON line."""
    with audit_path.open("a", encoding="utf-8") as fh:
        fh.write(record.model_dump_json() + "\n")


def record_decision(
    *,
    finding_id: str,
    action: str,
    reviewer: str,
    findings_path: Path = Path("findings.json"),
    audit_path: Path = Path("audit_log.jsonl"),
) -> list[Finding]:
    """Update a finding's status ('approved' or 'rejected') and append an audit record."""
    if action not in {"approved", "rejected"}:
        raise ValueError(f"Unsupported review action: {action!r}")

    findings = load_findings(findings_path)
    updated: list[Finding] = []
    target: Finding | None = None

    for f in findings:
        if f.id == finding_id:
            target = f.model_copy(update={"status": action})
            updated.append(target)
        else:
            updated.append(f)

    if target is None:
        raise KeyError(f"Finding not found: {finding_id}")

    save_findings(updated, findings_path)
    append_audit_record(
        AuditRecord(
            finding_id=target.id,
            action=action,
            reviewer=reviewer,
            time=datetime.now(timezone.utc).isoformat(),
            old_text=target.affected_claim,
            new_text=target.proposed_edit or target.affected_claim,
        ),
        audit_path=audit_path,
    )
    return updated
