"""Deterministic risk scoring and owner assignment from ripple.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

RISK_ORDER: dict[str, int] = {"High": 0, "Medium": 1, "Low": 2}


@dataclass(frozen=True)
class RiskConfig:
    """Parsed configuration from ripple.yaml."""

    document_types: dict[str, str]
    owners: dict[str, str]
    default_owner: str
    high_paths: tuple[str, ...]
    high_categories: tuple[str, ...]
    high_keywords: tuple[str, ...]
    medium_paths: tuple[str, ...]
    medium_categories: tuple[str, ...]
    default_risk: str


def load_risk_config(config_path: Path | str = "ripple.yaml") -> RiskConfig:
    """Load and normalize ripple.yaml into a RiskConfig."""
    data: dict[str, Any] = yaml.safe_load(Path(config_path).read_text(encoding="utf-8")) or {}
    owners = dict(data.get("owners", {}))
    default_owner = str(owners.pop("default", "@docs-owner"))
    rules = data.get("risk_rules", {})
    return RiskConfig(
        document_types=dict(data.get("document_types", {})),
        owners=owners,
        default_owner=default_owner,
        high_paths=tuple(rules.get("high_paths", [])),
        high_categories=tuple(rules.get("high_categories", [])),
        high_keywords=tuple(rules.get("high_keywords", [])),
        medium_paths=tuple(rules.get("medium_paths", [])),
        medium_categories=tuple(rules.get("medium_categories", [])),
        default_risk=str(rules.get("default_risk", "Low")),
    )


def resolve_owner(file_path: str, config: RiskConfig) -> str:
    """Return the configured owner for file_path."""
    for prefix, owner in config.owners.items():
        if file_path.startswith(prefix):
            return owner
    return config.default_owner


def resolve_doc_type(file_path: str, config: RiskConfig) -> str:
    """Return the configured document type for file_path."""
    for prefix, doc_type in config.document_types.items():
        if file_path.startswith(prefix):
            return doc_type
    return "other"


def score_risk(
    *,
    file_path: str,
    change: str,
    reason: str,
    config: RiskConfig,
) -> str:
    """Assign High, Medium, or Low risk deterministically using ripple.yaml rules."""
    text = f"{change} {reason}".lower()

    if any(file_path.startswith(p) or file_path == p for p in config.high_paths):
        return "High"
    if any(cat in text for cat in config.high_categories):
        return "High"
    if any(kw in text for kw in config.high_keywords):
        return "High"

    if any(file_path.startswith(p) or file_path == p for p in config.medium_paths):
        return "Medium"
    if any(cat in text for cat in config.medium_categories):
        return "Medium"

    return config.default_risk
