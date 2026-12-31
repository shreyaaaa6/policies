"""Full-corpus audit scanning all stored policy claims against downstream claims."""

from __future__ import annotations

from pathlib import Path

from ripple.cli import check_changed_files
from ripple.risk import RiskConfig, load_risk_config
from ripple.schema import Finding


def run_full_audit(
    *,
    docs_root: Path = Path("data/docs"),
    config_path: Path = Path("ripple.yaml"),
    config: RiskConfig | None = None,
    db_path: Path = Path("ripple.db"),
) -> list[Finding]:
    """Scan all policy files under docs_root/policies against indexed downstream claims."""
    cfg = config or load_risk_config(config_path)
    policy_files = [
        p.resolve().relative_to(docs_root.resolve()).as_posix()
        for p in sorted((docs_root / "policies").glob("*.md"))
    ]
    return check_changed_files(
        docs_root=docs_root,
        changed_files=policy_files,
        config=cfg,
        db_path=db_path,
    )
