"""Tests for ripple.risk and ripple.report."""

from pathlib import Path

from ripple.cli import check_changed_files, main as cli_main
from ripple.report import STICKY_MARKER, render_pr_comment
from ripple.risk import load_risk_config, resolve_owner, score_risk_with_reason
from ripple.schema import Claim, Finding
from ripple.store import ClaimStore


def _seed_store(db_path: Path) -> None:
    store = ClaimStore(db_path)
    store.save_claims(
        [
            Claim(
                id="p-ref",
                subject="refund_window",
                attribute="duration",
                value="14",
                unit="days",
                scope="Standard",
                file="policies/refund-policy.md",
                line=6,
                quote="within **14 days** of their initial purchase.",
            ),
            Claim(
                id="d-ref",
                subject="refund_window",
                attribute="duration",
                value="30",
                unit="days",
                scope="Standard",
                file="support/refund-howto.md",
                line=5,
                quote="We offer a 30-day money-back guarantee on all initial Standard plan purchases.",
            ),
        ]
    )


def test_risk_scoring_and_owners_from_yaml() -> None:
    """Risk levels, reasons, and owners come deterministically from ripple.yaml."""
    cfg_path = Path(__file__).resolve().parent.parent / "ripple.yaml"
    cfg = load_risk_config(cfg_path)

    assert resolve_owner("emails/refund-confirmation.md", cfg) == "@lifecycle-team"
    assert resolve_owner("support/api-quickstart.md", cfg) == "@support-ops"
    assert resolve_owner("unknown/file.md", cfg) == "@docs-owner"

    assert score_risk_with_reason(file_path="emails/refund-confirmation.md", config=cfg) == (
        "High",
        "Customer-facing document",
    )
    assert score_risk_with_reason(file_path="internal/playbook.md", config=cfg) == (
        "Medium",
        "Internal guidance document",
    )
    assert score_risk_with_reason(file_path="unknown/ref.md", config=cfg) == (
        "Low",
        "Other reference document",
    )


def test_cli_check_changed_files_finds_conflicts(tmp_path: Path) -> None:
    """Checking a changed policy file surfaces ranked findings from ClaimStore."""
    root = Path(__file__).resolve().parent.parent
    db_path = tmp_path / "ripple.db"
    _seed_store(db_path)
    cfg = load_risk_config(root / "ripple.yaml")

    findings = check_changed_files(
        docs_root=root / "data" / "docs",
        changed_files=["data/docs/policies/refund-policy.md"],
        config=cfg,
        db_path=db_path,
    )
    assert len(findings) == 1
    assert findings[0].file == "support/refund-howto.md"
    assert findings[0].risk == "High"
    assert findings[0].risk_reason == "Customer-facing document"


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
        risk_reason="Customer-facing document",
        owner="@support-ops",
    )
    rendered = render_pr_comment([finding])
    assert STICKY_MARKER in rendered
    assert "`support/refund-howto.md`" in rendered
    assert "@support-ops" in rendered


def test_cli_check_renders_pr_comment_file_locally(tmp_path: Path) -> None:
    """CLI check writes both findings.json and sticky PR comment Markdown locally."""
    root = Path(__file__).resolve().parent.parent
    db_path = tmp_path / "ripple.db"
    _seed_store(db_path)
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
            str(db_path),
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
