"""Local review workflow: load findings, render diffs, record audit trail, apply edits."""

from __future__ import annotations

import difflib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from ripple.schema import AuditRecord, Claim, Finding
from ripple.store import ClaimStore


def escape_markdown_dollars(text: str) -> str:
    """Escape '$' so Streamlit Markdown does not treat prices like '$15' as LaTeX math."""
    return text.replace("$", "\\$")


def deduplicate_findings(findings: list[Finding]) -> list[Finding]:
    """Return findings deduplicated by (file, line), preserving order."""
    seen: set[tuple[str, int]] = set()
    unique: list[Finding] = []
    for f in findings:
        loc = (f.file, f.line)
        if loc in seen:
            continue
        seen.add(loc)
        unique.append(f)
    return unique


def load_findings(path: Path = Path("findings.json")) -> list[Finding]:
    """Load findings from a JSON file, deduplicating by (file, line)."""
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return deduplicate_findings([Finding(**item) for item in raw])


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


def apply_approved_edits(
    *,
    reviewer: str,
    docs_root: Path = Path("data/docs"),
    findings_path: Path = Path("findings.json"),
    audit_path: Path = Path("audit_log.jsonl"),
) -> list[Finding]:
    """Apply all approved findings to their target Markdown files and log 'applied'."""
    findings = load_findings(findings_path)
    updated: list[Finding] = []
    now = datetime.now(timezone.utc).isoformat()

    for f in findings:
        if f.status != "approved" or not f.proposed_edit or f.proposed_edit == f.affected_claim:
            updated.append(f)
            continue

        target = docs_root / f.file
        if not target.exists():
            updated.append(f)
            continue

        lines = target.read_text(encoding="utf-8").splitlines()
        if not (1 <= f.line <= len(lines)):
            updated.append(f)
            continue

        if lines[f.line - 1].strip() != f.affected_claim.strip():
            updated.append(f)
            continue

        lines[f.line - 1] = f.proposed_edit
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")

        applied = f.model_copy(update={"status": "applied"})
        updated.append(applied)
        append_audit_record(
            AuditRecord(
                finding_id=f.id,
                action="applied",
                reviewer=reviewer,
                time=now,
                old_text=f.affected_claim,
                new_text=f.proposed_edit,
            ),
            audit_path=audit_path,
        )

    save_findings(updated, findings_path)
    return updated


def backup_policy_once(
    *,
    policy_rel_path: str,
    docs_root: Path = Path("data/docs"),
    backup_dir: Path = Path(".ripple_backups"),
) -> Path:
    """Save the first pre-edit copy of a policy file; never overwrite until restored."""
    source = docs_root / policy_rel_path
    backup_file = backup_dir / policy_rel_path
    if not backup_file.exists():
        backup_file.parent.mkdir(parents=True, exist_ok=True)
        backup_file.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return backup_file


def restore_backed_up_policies(
    *,
    docs_root: Path = Path("data/docs"),
    backup_dir: Path = Path(".ripple_backups"),
) -> list[str]:
    """Restore only policy files backed up before UI edits and remove their backup copies."""
    if not backup_dir.exists():
        return []
    restored: list[str] = []
    for backup_file in sorted(backup_dir.rglob("*.md")):
        rel = backup_file.resolve().relative_to(backup_dir.resolve()).as_posix()
        target = docs_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(backup_file.read_bytes())
        backup_file.unlink()
        restored.append(rel)
    return restored


def backup_file_once(
    *,
    rel_path: str,
    docs_root: Path = Path("data/docs"),
    backup_dir: Path = Path(".ripple_backups"),
) -> Path:
    """Save the first pre-edit byte-exact copy of any doc file; never overwrite until restored."""
    source = docs_root / rel_path
    backup_file = backup_dir / rel_path
    if not backup_file.exists():
        backup_file.parent.mkdir(parents=True, exist_ok=True)
        backup_file.write_bytes(source.read_bytes())
    return backup_file


def backup_claims_once(
    *,
    rel_path: str,
    store: ClaimStore,
    backup_dir: Path = Path(".ripple_backups"),
) -> Path:
    """Save the first ClaimStore snapshot for rel_path before patching; never overwrite until restored."""
    claims_backup = backup_dir / "_claims" / f"{rel_path}.json"
    if not claims_backup.exists():
        claims_backup.parent.mkdir(parents=True, exist_ok=True)
        claims = [c.model_dump() for c in store.list_claims(file=rel_path)]
        claims_backup.write_text(json.dumps(claims, indent=2), encoding="utf-8")
    return claims_backup


def restore_backed_up_claims(
    *,
    rel_path: str,
    store: ClaimStore,
    backup_dir: Path = Path(".ripple_backups"),
) -> None:
    """Restore ClaimStore entries for rel_path from its pre-patch snapshot if present."""
    claims_backup = backup_dir / "_claims" / f"{rel_path}.json"
    if not claims_backup.exists():
        return
    raw = json.loads(claims_backup.read_text(encoding="utf-8"))
    store.delete_claims_for_file(rel_path)
    if raw:
        store.save_claims([Claim(**item) for item in raw])
    claims_backup.unlink()


def apply_single_line_patch(
    *,
    target_path: Path,
    line_no: int,
    expected_current: str,
    replacement: str,
) -> None:
    """Atomically replace a single line in target_path, preserving line endings and encoding."""
    raw_bytes = target_path.read_bytes()
    text = raw_bytes.decode("utf-8")
    lines_with_endings = text.splitlines(keepends=True)

    if not (1 <= line_no <= len(lines_with_endings)):
        raise ValueError(f"Line {line_no} is out of range for {target_path.name}; please check again.")

    orig_line_full = lines_with_endings[line_no - 1]
    if orig_line_full.endswith("\r\n"):
        ending = "\r\n"
        orig_body = orig_line_full[:-2]
    elif orig_line_full.endswith("\n"):
        ending = "\n"
        orig_body = orig_line_full[:-1]
    elif orig_line_full.endswith("\r"):
        ending = "\r"
        orig_body = orig_line_full[:-1]
    else:
        ending = ""
        orig_body = orig_line_full

    if orig_body != expected_current:
        raise ValueError("Line changed since last check; please check again.")

    lines_with_endings[line_no - 1] = replacement + ending
    new_bytes = "".join(lines_with_endings).encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(dir=target_path.parent, prefix=".ripple_tmp_")
    try:
        with os.fdopen(fd, "wb") as tmp_fh:
            tmp_fh.write(new_bytes)
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
