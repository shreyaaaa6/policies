"""Tests for ripple.audit, ripple.patch, and ripple.review."""

from pathlib import Path

from ripple.audit import run_full_audit
from ripple.patch import attach_proposed_edits, draft_minimal_edit
from ripple.review import apply_approved_edits, record_decision, save_findings
from ripple.schema import Finding


def test_full_audit_scans_all_policies() -> None:
    """Full audit scans all policy docs and returns ranked findings."""
    root = Path(__file__).resolve().parent.parent
    findings = run_full_audit(
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
    )
    assert len(findings) >= 6
    assert findings[0].risk == "High"


def test_draft_minimal_edit_preserves_formatting() -> None:
    """Minimal edit replaces the outdated value while preserving Markdown and hyphenation."""
    old = "- **Standard Plans:** We offer a 30-day money-back guarantee on all initial Standard plan purchases."
    new = draft_minimal_edit(
        old_line=old,
        reason="duration mismatch: doc has '30-day', policy is '14 days'",
        changed_claim="refund window 14 days",
    )
    assert "14-day money-back guarantee" in new
    assert new.startswith("- **Standard Plans:**")


def test_record_decision_writes_append_only_audit_log(tmp_path: Path) -> None:
    """Approving or rejecting updates status and appends an AuditRecord JSON line."""
    findings_path = tmp_path / "findings.json"
    audit_path = tmp_path / "audit_log.jsonl"
    f = Finding(
        id="fnd-test1",
        changed_claim="refund window 14 days",
        affected_claim="30-day money-back guarantee",
        file="support/refund-howto.md",
        line=5,
        reason="duration mismatch",
        risk="High",
        owner="@support-ops",
        proposed_edit="14-day money-back guarantee",
    )
    save_findings([f], findings_path)

    updated = record_decision(
        finding_id="fnd-test1",
        action="approved",
        reviewer="shreya",
        findings_path=findings_path,
        audit_path=audit_path,
    )
    assert updated[0].status == "approved"
    lines = audit_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert '"action":"approved"' in lines[0]


def test_apply_approved_edits_updates_target_file(tmp_path: Path) -> None:
    """Approved findings are safely applied to the target Markdown file and logged."""
    docs_root = tmp_path / "docs"
    doc_file = docs_root / "support" / "refund-howto.md"
    doc_file.parent.mkdir(parents=True)
    doc_file.write_text("# Refund\n\n30-day money-back guarantee\n", encoding="utf-8")

    findings_path = tmp_path / "findings.json"
    audit_path = tmp_path / "audit_log.jsonl"
    f = Finding(
        id="fnd-apply1",
        changed_claim="refund window 14 days",
        affected_claim="30-day money-back guarantee",
        file="support/refund-howto.md",
        line=3,
        reason="duration mismatch",
        risk="High",
        owner="@support-ops",
        proposed_edit="14-day money-back guarantee",
        status="approved",
    )
    save_findings([f], findings_path)

    updated = apply_approved_edits(
        reviewer="shreya",
        docs_root=docs_root,
        findings_path=findings_path,
        audit_path=audit_path,
    )
    assert updated[0].status == "applied"
    assert "14-day money-back guarantee" in doc_file.read_text(encoding="utf-8")
    assert '"action":"applied"' in audit_path.read_text(encoding="utf-8")


def test_audit_subject_attribute_scope_and_single_patch_rules() -> None:
    """Audit must ignore unrelated 12-month/10% traps, catch 25 GB->50 GB & 72h->48h & 30->14d, and never emit duplicate patches per line."""
    root = Path(__file__).resolve().parent.parent
    findings = run_full_audit(
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
    )
    findings = attach_proposed_edits(findings, docs_root=root / "data" / "docs")

    files_and_lines = {(f.file, f.line) for f in findings}

    # 1. Traps / unrelated items must give no finding
    assert ("emails/security-audit-notice.md", 7) not in files_and_lines
    assert not any("10%" in f.reason for f in findings)

    # 2. 30 to 14 day refund must still be caught
    assert ("support/refund-howto.md", 5) in files_and_lines
    assert ("emails/refund-confirmation.md", 5) in files_and_lines
    assert ("marketing/faq.md", 5) in files_and_lines

    # 3. Every value on a line read: 25 GB -> 50 GB, and 72 hours -> 48 hours
    pro_storage = [f for f in findings if f.file == "marketing/pricing-page.md" and f.line == 11]
    assert len(pro_storage) == 1
    assert "50 gb" in pro_storage[0].reason.lower()

    webhook = [f for f in findings if f.file == "support/api-quickstart.md" and f.line == 6]
    assert len(webhook) == 1
    assert "48 hours" in webhook[0].reason.lower()

    # 4. Never produce two different patches for the same value on a line
    by_loc: dict[tuple[str, int], set[str]] = {}
    for f in findings:
        by_loc.setdefault((f.file, f.line), set()).add(f.proposed_edit)
    assert all(len(edits) == 1 for edits in by_loc.values())




