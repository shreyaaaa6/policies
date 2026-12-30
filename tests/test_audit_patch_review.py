"""Tests for ripple.audit, ripple.patch, and ripple.review."""

from pathlib import Path

from ripple.audit import run_full_audit
from ripple.patch import draft_minimal_edit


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

