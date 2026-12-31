"""Tests for ripple.audit, ripple.patch, and ripple.review."""

import shutil
from pathlib import Path

import pytest

from ripple.audit import run_full_audit
from ripple.cli import check_changed_files, check_policy_edit
from ripple.patch import draft_minimal_edit
from ripple.review import (
    apply_approved_edits,
    backup_policy_once,
    deduplicate_findings,
    escape_markdown_dollars,
    record_decision,
    restore_backed_up_policies,
    save_findings,
)
from ripple.risk import load_risk_config
from ripple.schema import Claim, Finding
from ripple.store import ClaimStore


def _populate_test_store(db_path: Path) -> ClaimStore:
    store = ClaimStore(db_path)
    store.save_claims(
        [
            Claim(
                id="p-trial",
                subject="free_trial",
                attribute="duration",
                value="14",
                unit="days",
                scope="all",
                file="policies/pricing-policy.md",
                line=12,
                quote="Every new workspace starts with a **14-day** free trial with full Pro features.",
            ),
            Claim(
                id="p-storage",
                subject="plan_storage",
                attribute="storage",
                value="50",
                unit="GB",
                scope="Pro",
                file="policies/pricing-policy.md",
                line=7,
                quote="- **Pro:** **$39/seat/month** billed monthly, includes **50 GB** of attachment storage per seat.",
            ),
            Claim(
                id="d-trial",
                subject="free_trial",
                attribute="duration",
                value="21",
                unit="days",
                scope="Starter",
                file="marketing/pricing-page.md",
                line=7,
                quote="- Start with a 21-day trial, no credit card needed",
            ),
            Claim(
                id="d-storage",
                subject="plan_storage",
                attribute="storage",
                value="25",
                unit="GB",
                scope="Pro",
                file="marketing/pricing-page.md",
                line=11,
                quote="- 25 GB storage per seat for ticket attachments",
            ),
            Claim(
                id="d-unclear",
                subject="free_trial",
                attribute="duration",
                value="several weeks",
                unit="",
                scope="all",
                file="support/data-import-guide.md",
                line=6,
                quote="- You can test the full importer risk-free during your trial.",
            ),
            Claim(
                id="d-other",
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
    return store


def test_full_audit_scans_stored_claims(tmp_path: Path) -> None:
    """Full audit scans all policy docs against ClaimStore and returns ranked findings."""
    root = Path(__file__).resolve().parent.parent
    db_path = tmp_path / "ripple.db"
    _populate_test_store(db_path)

    findings = run_full_audit(
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
        db_path=db_path,
    )
    assert len(findings) >= 2
    assert findings[0].risk == "High"


def test_draft_minimal_edit_preserves_formatting() -> None:
    """Minimal edit handles rates, durations, prices, percents, storage, seats, and word-numbers."""
    # Rate (keeps exact wording: API calls a minute & requests per minute)
    assert (
        draft_minimal_edit(
            old_line="Standard workspaces support 60 API calls a minute per token.",
            reason="rate mismatch: doc has '60 req/min', policy is '20 req/min'",
            changed_claim="api_rate_limit 20 req/min",
        )
        == "Standard workspaces support 20 API calls a minute per token."
    )
    assert (
        draft_minimal_edit(
            old_line="- **Rate Limit:** Standard workspaces can send up to 60 requests per minute per token.",
            reason="rate mismatch: doc has '60 req/min', policy is '20 req/min'",
            changed_claim="api_rate_limit 20 req/min",
        )
        == "- **Rate Limit:** Standard workspaces can send up to 20 requests per minute per token."
    )
    # Duration (same unit hyphenated, and unit change)
    assert (
        draft_minimal_edit(
            old_line="- **Standard Plans:** We offer a 30-day money-back guarantee on all initial Standard plan purchases.",
            reason="duration mismatch: doc has '30 days', policy is '14 days'",
            changed_claim="refund_window 14 days",
        )
        == "- **Standard Plans:** We offer a 14-day money-back guarantee on all initial Standard plan purchases."
    )
    assert (
        draft_minimal_edit(
            old_line="- **Critical Incidents (P1):** Our on-call engineers respond to P1 outages within 1 hour, 24/7.",
            reason="duration mismatch: doc has '1 hour', policy is '30 minutes'",
            changed_claim="incident_response 30 minutes",
        )
        == "- **Critical Incidents (P1):** Our on-call engineers respond to P1 outages within 30 minutes, 24/7."
    )
    # Price, percentage, storage, seats
    assert (
        draft_minimal_edit(
            old_line="## Starter — $15/seat/month",
            reason="currency mismatch: doc has '$15', policy is '$19'",
            changed_claim="plan_price $19",
        )
        == "## Starter — $19/seat/month"
    )
    assert (
        draft_minimal_edit(
            old_line="- **Pro Plan Uptime:** We guarantee 99.5% monthly uptime for all Pro workspaces.",
            reason="percent mismatch: doc has '99.5%', policy is '99.9%'",
            changed_claim="uptime_target 99.9%",
        )
        == "- **Pro Plan Uptime:** We guarantee 99.9% monthly uptime for all Pro workspaces."
    )
    assert (
        draft_minimal_edit(
            old_line="- 25 GB storage per seat for ticket attachments",
            reason="storage mismatch: doc has '25 GB', policy is '50 GB'",
            changed_claim="plan_storage 50 GB",
        )
        == "- 50 GB storage per seat for ticket attachments"
    )
    assert (
        draft_minimal_edit(
            old_line="Accounts with 5+ seats get onboarding.",
            reason="seats mismatch: doc has '5', policy is '10 seats'",
            changed_claim="onboarding_call 10 seats",
        )
        == "Accounts with 10+ seats get onboarding."
    )
    # Numbers written as words (same unit & unit change)
    assert (
        draft_minimal_edit(
            old_line="Because you are setting up a workspace for teams of five or more, you qualify.",
            reason="seats mismatch: doc has '5', policy is '10 seats'",
            changed_claim="onboarding_call 10 seats",
        )
        == "Because you are setting up a workspace for teams of 10 or more, you qualify."
    )
    assert (
        draft_minimal_edit(
            old_line="Standard plans are eligible for a full refund within a month of purchase.",
            reason="duration mismatch: doc has '1 month', policy is '14 days'",
            changed_claim="refund_window 14 days",
        )
        == "Standard plans are eligible for a full refund within 14 days of purchase."
    )
    assert (
        draft_minimal_edit(
            old_line="KiteDesk keeps your data for three months in soft-delete.",
            reason="duration mismatch: doc has '3 months', policy is '30 days'",
            changed_claim="data_retention 30 days",
        )
        == "KiteDesk keeps your data for 30 days in soft-delete."
    )
    assert (
        draft_minimal_edit(
            old_line="You can test the full importer risk-free during your three-week trial.",
            reason="duration mismatch: doc has '3 weeks', policy is '14 days'",
            changed_claim="free_trial 14 days",
        )
        == "You can test the full importer risk-free during your 14-day trial."
    )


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


def test_claim_store_audit_and_pr_check_use_stored_claims(tmp_path: Path) -> None:
    """Both audit and PR check use stored ClaimStore (subject, attribute, scope) and route 'other' to Check manually."""
    db_path = tmp_path / "ripple.db"
    _populate_test_store(db_path)

    root = Path(__file__).resolve().parent.parent
    cfg = load_risk_config(root / "ripple.yaml")

    pr_findings = check_changed_files(
        docs_root=root / "data" / "docs",
        changed_files=["data/docs/policies/pricing-policy.md"],
        config=cfg,
        db_path=db_path,
    )
    assert any(f.file == "marketing/pricing-page.md" and f.line == 7 for f in pr_findings)
    assert any(f.file == "marketing/pricing-page.md" and f.line == 11 for f in pr_findings)
    manual = [f for f in pr_findings if f.reason.startswith("Check manually")]
    assert len(manual) == 1
    assert manual[0].file == "support/data-import-guide.md"
    assert manual[0].proposed_edit == ""
    assert not any(f.file == "support/eu-data-residency.md" for f in pr_findings)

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


def test_check_policy_edit_errors_when_unindexed(tmp_path: Path) -> None:
    """Checking impact when downstream documents are not indexed raises a clear RuntimeError."""
    root = Path(__file__).resolve().parent.parent
    empty_db = tmp_path / "empty.db"
    ClaimStore(empty_db)
    with pytest.raises(RuntimeError, match="not been indexed"):
        check_policy_edit(
            policy_rel_path="policies/refund-policy.md",
            old_text="14 days",
            new_text="7 days",
            docs_root=root / "data" / "docs",
            config_path=root / "ripple.yaml",
            db_path=empty_db,
        )


def test_two_edits_followed_by_restore_preserves_first_backup(tmp_path: Path) -> None:
    """First backup of a policy file is never overwritten by a second edit until restored."""
    docs_root = tmp_path / "docs"
    backup_dir = tmp_path / ".ripple_backups"
    policy_rel = "policies/refund-policy.md"
    policy_path = docs_root / policy_rel
    policy_path.parent.mkdir(parents=True)
    policy_path.write_text("Original 14 days\n", encoding="utf-8")

    # Edit 1
    backup_policy_once(policy_rel_path=policy_rel, docs_root=docs_root, backup_dir=backup_dir)
    policy_path.write_text("First edit 7 days\n", encoding="utf-8")

    # Edit 2 — must NOT overwrite the first backup
    backup_policy_once(policy_rel_path=policy_rel, docs_root=docs_root, backup_dir=backup_dir)
    policy_path.write_text("Second edit 3 days\n", encoding="utf-8")

    restored = restore_backed_up_policies(docs_root=docs_root, backup_dir=backup_dir)
    assert restored == [policy_rel]
    assert policy_path.read_text(encoding="utf-8") == "Original 14 days\n"
    assert not (backup_dir / policy_rel).exists()


def test_full_end_to_end_flow_on_temp_copy(tmp_path: Path) -> None:
    """Full flow on a temporary copy: audit -> approve -> apply -> audit record."""
    root = Path(__file__).resolve().parent.parent
    temp_docs = tmp_path / "docs"
    shutil.copytree(root / "data" / "docs", temp_docs)
    db_path = tmp_path / "ripple.db"
    _populate_test_store(db_path)

    findings_path = tmp_path / "findings.json"
    audit_path = tmp_path / "audit_log.jsonl"

    findings = run_full_audit(
        docs_root=temp_docs,
        config_path=root / "ripple.yaml",
        db_path=db_path,
    )
    save_findings(findings, findings_path)

    target_finding = next(
        f for f in findings if f.file == "marketing/pricing-page.md" and f.line == 11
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
    assert "50 GB" in (temp_docs / "marketing" / "pricing-page.md").read_text(encoding="utf-8")
    assert '"action":"applied"' in audit_path.read_text(encoding="utf-8")


def test_app_restore_button_via_streamlit_apptest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Clicking 'Restore sample documents' in the Streamlit UI restores the file and editor_text without crashing."""
    from streamlit.testing.v1 import AppTest

    root = Path(__file__).resolve().parent.parent
    temp_docs = tmp_path / "docs"
    shutil.copytree(root / "data" / "docs", temp_docs)
    backup_dir = tmp_path / ".ripple_backups"
    db_path = tmp_path / "ripple.db"
    _populate_test_store(db_path)

    # Simulate an edited first-policy file with an existing first backup
    first_policy = sorted((temp_docs / "policies").glob("*.md"))[0]
    rel = first_policy.resolve().relative_to(temp_docs.resolve()).as_posix()
    original_text = first_policy.read_text(encoding="utf-8")
    backup_policy_once(policy_rel_path=rel, docs_root=temp_docs, backup_dir=backup_dir)
    first_policy.write_text("EDITED POLICY TEXT", encoding="utf-8")

    monkeypatch.setenv("RIPPLE_DOCS_ROOT", str(temp_docs))
    monkeypatch.setenv("RIPPLE_CONFIG_PATH", str(root / "ripple.yaml"))
    monkeypatch.setenv("RIPPLE_DB_PATH", str(db_path))
    monkeypatch.setenv("RIPPLE_BACKUP_DIR", str(backup_dir))

    at = AppTest.from_file(str(root / "app" / "review.py")).run()
    assert not at.exception

    restore_btn = next(b for b in at.button if b.label == "Restore sample documents")
    restore_btn.click().run()

    assert not at.exception
    assert first_policy.read_text(encoding="utf-8") == original_text
    assert at.text_area[0].value == original_text

