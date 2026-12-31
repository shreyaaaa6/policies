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
    risk_by_doc_type: dict[str, tuple[str, str]]


def load_risk_config(config_path: Path | str = "ripple.yaml") -> RiskConfig:
    """Load and normalize ripple.yaml into a RiskConfig."""
    data: dict[str, Any] = yaml.safe_load(Path(config_path).read_text(encoding="utf-8")) or {}
    owners = dict(data.get("owners", {}))
    default_owner = str(owners.pop("default", "@docs-owner"))
    raw_risk = data.get("risk_by_doc_type", {})
    risk_by_doc_type: dict[str, tuple[str, str]] = {}
    for doc_type, entry in raw_risk.items():
        if isinstance(entry, dict):
            risk_by_doc_type[doc_type] = (
                str(entry.get("risk", "Low")),
                str(entry.get("reason", "Other reference document")),
            )
    if "other" not in risk_by_doc_type:
        risk_by_doc_type["other"] = ("Low", "Other reference document")

    return RiskConfig(
        document_types=dict(data.get("document_types", {})),
        owners=owners,
        default_owner=default_owner,
        risk_by_doc_type=risk_by_doc_type,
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


def score_risk_with_reason(
    *,
    file_path: str,
    config: RiskConfig,
) -> tuple[str, str]:
    """Assign (risk, reason) deterministically from ripple.yaml document_types."""
    doc_type = resolve_doc_type(file_path, config)
    return config.risk_by_doc_type.get(doc_type, config.risk_by_doc_type["other"])


def score_risk(
    *,
    file_path: str,
    change: str = "",
    reason: str = "",
    config: RiskConfig,
) -> str:
    """Assign High, Medium, or Low risk deterministically using ripple.yaml rules."""
    risk, _ = score_risk_with_reason(file_path=file_path, config=config)
    return risk
