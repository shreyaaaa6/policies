"""Tests for ripple.match and ripple.compare."""

import json
from pathlib import Path

from ripple.cli import check_policy_edit
from ripple.compare import (
    _scopes_compatible,
    compare_quantities,
    compare_stored_claims,
    detect_trap_or_scope,
    extract_quantities,
    normalize_paraphrases,
)
from ripple.llm import LLMClient
from ripple.match import collect_candidate_lines, retrieve_candidates
from ripple.schema import Claim
from ripple.store import ClaimStore


def test_retrieve_candidates_ranks_relevant_lines_highest() -> None:
    """Embedding retrieval surfaces refund lines for a refund policy query."""
    docs_root = Path(__file__).resolve().parent.parent / "data" / "docs"
    lines = collect_candidate_lines(docs_root)
    results = retrieve_candidates("Standard plans refund window days purchase", lines, top_k=5)
    assert len(results) > 0
    top_files = [cand.file for cand, _ in results]
    assert any("refund" in f for f in top_files)


def test_compare_quantities_normalizes_units_and_dates() -> None:
    """Code comparison detects equivalent units (1 hour == 60 minutes) and mismatches."""
    q_hour = extract_quantities("within 1 hour")[0]
    q_60_min = extract_quantities("within 60 minutes")[0]
    q_30_min = extract_quantities("within 30 minutes")[0]

    assert not compare_quantities(q_60_min, q_hour).is_conflict
    res = compare_quantities(q_30_min, q_hour)
    assert res.is_conflict
    assert "duration mismatch" in res.reason

    d1 = extract_quantities("Effective 2026-01-01")[0]
    d2 = extract_quantities("Effective 2025-01-01")[0]
    assert compare_quantities(d1, d2).is_conflict


def test_paraphrases_and_scope_traps() -> None:
    """Paraphrases normalize to quantities and changelogs/case-studies are filtered out."""
    norm = normalize_paraphrases("eligible for a full refund within a month of purchase")
    qtys = extract_quantities(norm)
    assert any(q.category == "duration" and q.value == 30 * 1440.0 for q in qtys)

    assert detect_trap_or_scope("Upgraded Pro storage from 25 GB to 50 GB", "marketing/changelog-q4.md") is not None
    assert detect_trap_or_scope("We offer a 30-day money-back guarantee", "support/refund-howto.md") is None


def test_scope_all_matches_any_plan_but_distinct_plans_never_match() -> None:
    """Scope 'all' matches any specific plan, while two distinct specific plans never match."""
    for specific in ("standard", "starter", "pro", "enterprise", "p1", "p2"):
        assert _scopes_compatible("all", specific) is True
        assert _scopes_compatible(specific, "all") is True

    assert _scopes_compatible("pro", "enterprise") is False
    assert _scopes_compatible("standard", "enterprise") is False
    assert _scopes_compatible("starter", "pro") is False
    assert _scopes_compatible("p1", "p2") is False


def test_soft_delete_30_to_15_days_flags_overview_and_deletion_not_audit_log(tmp_path: Path) -> None:
    """Changing soft-delete from 30 to 15 days flags security-overview and account-deletion, not audit-log rules."""
    root = Path(__file__).resolve().parent.parent
    db_path = tmp_path / "ripple.db"
    store = ClaimStore(db_path)
    store.save_claims(
        [
            Claim(
                id="d-del",
                subject="data_retention",
                attribute="duration",
                value="90",
                unit="days",
                scope="all",
                file="support/account-deletion.md",
                line=5,
                quote="- Once deleted, your workspace data is retained for 90 days in case you need to restore it.",
            ),
            Claim(
                id="d-sec",
                subject="data_retention",
                attribute="duration",
                value="3",
                unit="months",
                scope="all",
                file="marketing/security-overview.md",
                line=6,
                quote="- **Data Deletion:** When you delete a workspace, KiteDesk keeps your data for three months in soft-delete before permanently removing it.",
            ),
            Claim(
                id="d-aud",
                subject="audit_log_retention",
                attribute="duration",
                value="90",
                unit="days",
                scope="Enterprise",
                file="support/eu-data-residency.md",
                line=5,
                quote="- EU-region Enterprise workspaces retain immutable compliance audit logs for 90 days while active.",
            ),
            Claim(
                id="d-bkp",
                subject="backup_retention",
                attribute="duration",
                value="30",
                unit="days",
                scope="all",
                file="emails/security-audit-notice.md",
                line=8,
                quote="- Encrypted database backup snapshots are retained for 30 days for disaster recovery.",
            ),
            Claim(
                id="d-obs",
                subject="audit_observation_window",
                attribute="duration",
                value="12",
                unit="months",
                scope="all",
                file="emails/security-audit-notice.md",
                line=7,
                quote="- The independent audit covered a 12-month observation window with zero critical findings.",
            ),
            Claim(
                id="d-other",
                subject="other",
                attribute="requirement",
                value="EU",
                scope="Enterprise",
                file="support/eu-data-residency.md",
                line=6,
                quote="- Customer ticket data remains pinned to EU servers at all times.",
            ),
        ]
    )

    old_policy = (root / "data" / "docs" / "policies" / "security-policy.md").read_text(encoding="utf-8")
    new_policy_15 = old_policy.replace("**30 days** before permanent purge", "**15 days** before permanent purge")

    def _mock_for_days(days: str) -> LLMClient:
        payload = json.dumps(
            [
                {
                    "subject": "data_retention",
                    "attribute": "duration",
                    "value": days,
                    "unit": "days",
                    "scope": "all",
                    "conditions": "when a workspace is deleted",
                    "line": 6,
                    "quote": f"When a workspace is deleted, customer data is held in soft-delete for **{days} days** before permanent purge.",
                }
            ]
        )
        return LLMClient(
            provider="mock",
            model="mock-v1",
            cache_path=tmp_path / f"cache_{days}.db",
            transport=lambda _s, _u: payload,
        )

    findings_15 = check_policy_edit(
        policy_rel_path="policies/security-policy.md",
        old_text=old_policy,
        new_text=new_policy_15,
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
        db_path=db_path,
        llm=_mock_for_days("15"),
    )
    assert {f.file for f in findings_15} == {
        "support/account-deletion.md",
        "marketing/security-overview.md",
    }
    assert all(not f.reason.startswith("Check manually") for f in findings_15)

    # Second edit: 30 -> 20 days against the original policy
    new_policy_20 = old_policy.replace("**30 days** before permanent purge", "**20 days** before permanent purge")
    findings_20 = check_policy_edit(
        policy_rel_path="policies/security-policy.md",
        old_text=old_policy,
        new_text=new_policy_20,
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
        db_path=db_path,
        llm=_mock_for_days("20"),
    )
    assert {f.file for f in findings_20} == {
        "support/account-deletion.md",
        "marketing/security-overview.md",
    }
    assert all("20 days" in f.reason for f in findings_20)
