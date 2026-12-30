"""Tests for ripple.match."""

from pathlib import Path

from ripple.match import collect_candidate_lines, retrieve_candidates


def test_retrieve_candidates_ranks_relevant_lines_highest() -> None:
    """Embedding retrieval surfaces refund lines for a refund policy query."""
    docs_root = Path(__file__).resolve().parent.parent / "data" / "docs"
    lines = collect_candidate_lines(docs_root)
    results = retrieve_candidates("Standard plans refund window days purchase", lines, top_k=5)
    assert len(results) > 0
    top_files = [cand.file for cand, _ in results]
    assert any("refund" in f for f in top_files)
