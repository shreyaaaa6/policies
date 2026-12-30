"""Tests for ripple.store."""

from pathlib import Path

from ripple.schema import Claim
from ripple.store import ClaimStore


def test_claim_store_roundtrip_and_filter(tmp_path: Path) -> None:
    """Claims can be saved, counted, filtered by file, and deleted."""
    store = ClaimStore(tmp_path / "claims.db")
    c1 = Claim(
        id="clm-a",
        subject="refund window",
        attribute="duration",
        value="14",
        unit="days",
        scope="Standard",
        file="policies/refund-policy.md",
        line=6,
        quote="within **14 days** of their initial purchase",
    )
    c2 = Claim(
        id="clm-b",
        subject="pro uptime",
        attribute="percentage",
        value="99.9%",
        file="policies/sla-policy.md",
        line=6,
        quote="guarantees **99.9%** monthly uptime",
    )

    assert store.save_claims([c1, c2]) == 2
    assert store.count() == 2
    assert store.list_claims(file="policies/refund-policy.md") == [c1]
    assert store.delete_claims_for_file("policies/refund-policy.md") == 1
    assert store.count() == 1
