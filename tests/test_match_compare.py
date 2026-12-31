"""Tests for ripple.match."""

from pathlib import Path

from ripple.compare import (
    _scopes_compatible,
    compare_quantities,
    detect_trap_or_scope,
    extract_quantities,
    normalize_paraphrases,
    run_engine,
)
from ripple.eval import evaluate, load_labels
from ripple.match import collect_candidate_lines, retrieve_candidates


def test_retrieve_candidates_ranks_relevant_lines_highest() -> None:
    """Embedding retrieval surfaces refund lines for a refund policy query."""
    docs_root = Path(__file__).resolve().parent.parent / "data" / "docs"
    lines = collect_candidate_lines(docs_root)
    results = retrieve_candidates("Standard plans refund window days purchase", lines, top_k=5)
    assert len(results) > 0
    top_files = [cand.file for cand, _ in results]
    assert any("refund" in f for f in top_files)


def test_compare_quantities_normalizes_units_and_dates() -> None:
    """Code comparison detects equivalent units (1 hour == 60 minutes) and mismatches."""
    q_hour = extract_quantities("within 1 hour")[0]
    q_60_min = extract_quantities("within 60 minutes")[0]
    q_30_min = extract_quantities("within 30 minutes")[0]

    assert not compare_quantities(q_60_min, q_hour).is_conflict
    res = compare_quantities(q_30_min, q_hour)
    assert res.is_conflict
    assert "duration mismatch" in res.reason

    d1 = extract_quantities("Effective 2026-01-01")[0]
    d2 = extract_quantities("Effective 2025-01-01")[0]
    assert compare_quantities(d1, d2).is_conflict


def test_paraphrases_and_scope_traps() -> None:
    """Paraphrases normalize to quantities and traps/scopes are filtered out."""
    norm = normalize_paraphrases("eligible for a full refund within a month of purchase")
    qtys = extract_quantities(norm)
    assert any(q.category == "duration" and q.value == 30 * 1440.0 for q in qtys)

    assert detect_trap_or_scope("Annual Enterprise agreements include a 30-day refund", "support/enterprise-refunds.md", "standard") is not None
    assert detect_trap_or_scope("Upgraded Pro storage from 25 GB to 50 GB", "marketing/changelog-q4.md", "standard") is not None
    assert detect_trap_or_scope("We offer a 30-day money-back guarantee", "support/refund-howto.md", "standard") is None


def test_engine_passes_dev_precision_gate() -> None:
    """Ripple engine achieves >= 70% precision and 0% trap rate on dev labels."""
    root = Path(__file__).resolve().parent.parent
    labels = load_labels(root / "data" / "labels_dev.jsonl")
    preds = run_engine(root / "data" / "docs", [lbl.change for lbl in labels])
    metrics = evaluate(labels, preds)
    assert metrics.precision >= 0.70
    assert metrics.recall >= 0.80
    assert metrics.trap_rate == 0.0


def test_scope_all_matches_any_plan_but_distinct_plans_never_match() -> None:
    """Scope 'all' matches any specific plan, while two distinct specific plans never match."""
    for specific in ("standard", "starter", "pro", "enterprise", "p1", "p2"):
        assert _scopes_compatible("all", specific) is True
        assert _scopes_compatible(specific, "all") is True

    assert _scopes_compatible("pro", "enterprise") is False
    assert _scopes_compatible("standard", "enterprise") is False
    assert _scopes_compatible("starter", "pro") is False
    assert _scopes_compatible("p1", "p2") is False




