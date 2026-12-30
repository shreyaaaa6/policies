"""Tests for ripple.audit, ripple.patch, and ripple.review."""

from pathlib import Path

from ripple.audit import run_full_audit
from ripple.patch import draft_minimal_edit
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



