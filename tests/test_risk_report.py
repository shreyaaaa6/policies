"""Tests for ripple.risk and ripple.report."""

from pathlib import Path

from ripple.risk import load_risk_config, resolve_owner, score_risk


def test_risk_scoring_and_owners_from_yaml() -> None:
    """Risk levels and owners come deterministically from ripple.yaml."""
    cfg_path = Path(__file__).resolve().parent.parent / "ripple.yaml"
    cfg = load_risk_config(cfg_path)

    assert resolve_owner("emails/refund-confirmation.md", cfg) == "@lifecycle-team"
    assert resolve_owner("support/api-quickstart.md", cfg) == "@support-ops"
    assert resolve_owner("unknown/file.md", cfg) == "@docs-owner"

    assert (
        score_risk(
            file_path="emails/refund-confirmation.md",
            change="refund window 30 to 14 days",
            reason="duration mismatch",
            config=cfg,
        )
        == "High"
    )
    assert (
        score_risk(
            file_path="support/api-quickstart.md",
            change="standard api rate limit 60 to 120 req/min",
            reason="rate mismatch",
            config=cfg,
        )
        == "Medium"
    )
