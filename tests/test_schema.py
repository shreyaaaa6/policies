"""Tests for ripple.schema."""

import pytest
from pydantic import ValidationError

from ripple.schema import Claim


def test_claim_valid_creation() -> None:
    """Claim accepts valid fields and applies defaults for optional strings."""
    claim = Claim(
        id="clm-001",
        subject="standard refund",
        attribute="window",
        value="14",
        unit="days",
        scope="Standard plans",
        file="policies/refund-policy.md",
        line=6,
        quote="Customers on Standard plans may request a full refund within **14 days** of their initial purchase.",
    )
    assert claim.id == "clm-001"
    assert claim.conditions == ""
    assert claim.line == 6


def test_claim_rejects_invalid_line() -> None:
    """Line numbers must be 1-based (>= 1)."""
    with pytest.raises(ValidationError):
        Claim(
            id="clm-002",
            subject="trial",
            attribute="length",
            value="14",
            file="policies/pricing-policy.md",
            line=0,
            quote="14-day free trial",
        )
