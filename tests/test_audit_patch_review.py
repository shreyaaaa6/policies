"""Tests for ripple.audit, ripple.patch, and ripple.review."""

import shutil
from pathlib import Path

from ripple.audit import run_full_audit
from ripple.cli import check_changed_files
from ripple.patch import attach_proposed_edits, draft_minimal_edit
from ripple.review import (
    apply_approved_edits,
    deduplicate_findings,
    escape_markdown_dollars,
    record_decision,
    save_findings,
)
from ripple.risk import load_risk_config
from ripple.schema import Claim, Finding
from ripple.store import ClaimStore


def test_full_audit_scans_all_policies() -> None:
    """Full audit scans all policy docs and returns ranked findings."""
    root = Path(__file__).resolve().parent.parent
    findings = run_full_audit(
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
        db_path=None,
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
        db_path=None,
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


def test_claim_store_audit_and_pr_check_use_stored_claims(tmp_path: Path) -> None:
    """Both audit and PR check use stored ClaimStore (subject, attribute, scope) and route 'other' to human review."""
    db_path = tmp_path / "ripple.db"
    store = ClaimStore(db_path)
    store.save_claims(
        [
            Claim(
                id="p1",
                subject="free_trial",
                attribute="duration",
                value="14",
                unit="days",
                scope="all",
                file="policies/pricing-policy.md",
                line=12,
                quote="14-day free trial",
            ),
            Claim(
                id="d1",
                subject="free_trial",
                attribute="duration",
                value="21",
                unit="days",
                scope="Starter",
                file="marketing/pricing-page.md",
                line=7,
                quote="Start with a 21-day trial",
            ),
            Claim(
                id="d2",
                subject="other",
                attribute="requirement",
                value="EU",
                scope="Enterprise",
                file="support/eu-data-residency.md",
                line=6,
                quote="Customer ticket data remains pinned to EU servers at all times.",
            ),
        ]
    )

    root = Path(__file__).resolve().parent.parent
    cfg = load_risk_config(root / "ripple.yaml")

    pr_findings = check_changed_files(
        docs_root=root / "data" / "docs",
        changed_files=["data/docs/policies/pricing-policy.md"],
        config=cfg,
        db_path=db_path,
    )
    assert any(f.file == "marketing/pricing-page.md" and f.line == 7 for f in pr_findings)
    human_review = [f for f in pr_findings if "needs human review" in f.reason]
    assert len(human_review) == 1
    assert human_review[0].proposed_edit == ""

    audit_findings = run_full_audit(
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
        db_path=db_path,
    )
    assert len(audit_findings) == len(pr_findings)


def test_review_ui_helpers_escape_dollars_and_deduplicate() -> None:
    """Dollar signs are escaped for Streamlit Markdown and duplicate (file, line) entries are dropped."""
    assert escape_markdown_dollars("doc has '$15', policy is '$19'") == "doc has '\\$15', policy is '\\$19'"
    f1 = Finding(
        id="fnd-1",
        changed_claim="c1",
        affected_claim="a1",
        file="a.md",
        line=5,
        reason="r1",
        risk="High",
        owner="@o",
    )
    f2 = f1.model_copy(update={"id": "fnd-2"})
    assert len(deduplicate_findings([f1, f2])) == 1


def test_full_end_to_end_flow_on_temp_copy(tmp_path: Path) -> None:
    """Full flow on a temporary copy: audit -> approve -> apply -> audit record."""
    root = Path(__file__).resolve().parent.parent
    temp_docs = tmp_path / "docs"
    shutil.copytree(root / "data" / "docs", temp_docs)

    findings_path = tmp_path / "findings.json"
    audit_path = tmp_path / "audit_log.jsonl"

    findings = run_full_audit(
        docs_root=temp_docs,
        config_path=root / "ripple.yaml",
        db_path=None,
    )
    findings = attach_proposed_edits(findings, docs_root=temp_docs)
    save_findings(findings, findings_path)

    target_finding = next(
        f for f in findings if f.file == "support/refund-howto.md" and f.line == 5
    )
    record_decision(
        finding_id=target_finding.id,
        action="approved",
        reviewer="shreya",
        findings_path=findings_path,
        audit_path=audit_path,
    )
    updated = apply_approved_edits(
        reviewer="shreya",
        docs_root=temp_docs,
        findings_path=findings_path,
        audit_path=audit_path,
    )

    applied_item = next(f for f in updated if f.id == target_finding.id)
    assert applied_item.status == "applied"
    assert "14-day" in (temp_docs / "support" / "refund-howto.md").read_text(encoding="utf-8")

    log_lines = audit_path.read_text(encoding="utf-8").splitlines()
    assert len(log_lines) == 2
    assert '"action":"approved"' in log_lines[0]
    assert '"action":"applied"' in log_lines[1]







