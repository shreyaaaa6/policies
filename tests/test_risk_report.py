"""Tests for ripple.risk and ripple.report."""

from pathlib import Path

from ripple.cli import check_changed_files, main as cli_main
from ripple.report import STICKY_MARKER, render_pr_comment
from ripple.risk import load_risk_config, resolve_owner, score_risk
from ripple.schema import Finding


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


def test_cli_check_changed_files_finds_conflicts() -> None:
    """Checking a changed policy file surfaces ranked findings with owners."""
    root = Path(__file__).resolve().parent.parent
    cfg = load_risk_config(root / "ripple.yaml")
    findings = check_changed_files(
        docs_root=root / "data" / "docs",
        changed_files=["data/docs/policies/refund-policy.md"],
        config=cfg,
    )
    assert len(findings) >= 1
    assert any(f.file == "support/refund-howto.md" for f in findings)
    assert all(f.risk in {"High", "Medium", "Low"} for f in findings)


def test_render_pr_comment_includes_sticky_marker() -> None:
    """PR comment includes sticky marker for both empty and non-empty findings."""
    empty = render_pr_comment([])
    assert STICKY_MARKER in empty
    assert "No downstream policy conflicts" in empty

    finding = Finding(
        id="fnd-1",
        changed_claim="refund window 14 days",
        affected_claim="30-day money-back guarantee",
        file="support/refund-howto.md",
        line=5,
        reason="duration mismatch: doc has '30-day', policy is '14 days'",
        risk="High",
        owner="@support-ops",
    )
    rendered = render_pr_comment([finding])
    assert STICKY_MARKER in rendered
    assert "`support/refund-howto.md`" in rendered
    assert "@support-ops" in rendered


def test_cli_check_renders_pr_comment_file_locally(tmp_path: Path) -> None:
    """CLI check writes both findings.json and sticky PR comment Markdown locally."""
    root = Path(__file__).resolve().parent.parent
    out_json = tmp_path / "findings.json"
    out_md = tmp_path / "pr_comment.md"

    rc = cli_main(
        [
            "check",
            "--docs-root",
            str(root / "data" / "docs"),
            "--config",
            str(root / "ripple.yaml"),
            "--db",
            str(tmp_path / "missing.db"),
            "--files",
            "data/docs/policies/refund-policy.md",
            "--out",
            str(out_json),
            "--comment-out",
            str(out_md),
        ]
    )
    assert rc == 0
    assert out_json.exists()
    comment = out_md.read_text(encoding="utf-8")
    assert STICKY_MARKER in comment
    assert "Ripple Policy Check" in comment
    assert "support/refund-howto.md" in comment



