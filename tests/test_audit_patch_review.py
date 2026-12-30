"""Tests for ripple.audit, ripple.patch, and ripple.review."""

from pathlib import Path

from ripple.audit import run_full_audit


def test_full_audit_scans_all_policies() -> None:
    """Full audit scans all policy docs and returns ranked findings."""
    root = Path(__file__).resolve().parent.parent
    findings = run_full_audit(
        docs_root=root / "data" / "docs",
        config_path=root / "ripple.yaml",
    )
    assert len(findings) >= 6
    assert findings[0].risk == "High"
