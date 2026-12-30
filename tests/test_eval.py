"""Tests for ripple.eval."""

from pathlib import Path

from ripple.baseline import run_keyword_baseline
from ripple.eval import LabelItem, PredictedFlag, evaluate, load_labels


def test_evaluate_counts_precision_recall_and_trap_rate() -> None:
    """Verify TP, FP, FN, and trap rate calculation."""
    labels = [
        LabelItem("C-1", "ch1", "a.md", 5, "direct", "conflict"),
        LabelItem("C-2", "ch1", "b.md", 10, "direct", "conflict"),
        LabelItem("T-1", "ch1", "c.md", 3, "trap", "no_conflict"),
        LabelItem("T-2", "ch1", "d.md", 4, "scope", "no_conflict"),
    ]
    preds = [
        PredictedFlag("a.md", 5, "ch1"),
        PredictedFlag("c.md", 3, "ch1"),
    ]
    metrics = evaluate(labels, preds)
    assert metrics.tp == 1
    assert metrics.fp == 1
    assert metrics.fn == 1
    assert metrics.fp_traps == 1
    assert metrics.precision == 0.5
    assert metrics.recall == 0.5
    assert metrics.trap_rate == 0.5


def test_load_dev_labels() -> None:
    """Dev labels load cleanly with 12 conflicts and 6 traps."""
    dev_path = Path(__file__).resolve().parent.parent / "data" / "labels_dev.jsonl"
    labels = load_labels(dev_path)
    assert len(labels) == 18
    assert sum(1 for lbl in labels if lbl.expected == "conflict") == 12
    assert sum(1 for lbl in labels if lbl.expected == "no_conflict") == 6


def test_keyword_baseline_runs_on_dev_set() -> None:
    """Keyword baseline runs cleanly on data/docs and produces measurable flags."""
    root = Path(__file__).resolve().parent.parent
    labels = load_labels(root / "data" / "labels_dev.jsonl")
    preds = run_keyword_baseline(root / "data" / "docs", [lbl.change for lbl in labels])
    metrics = evaluate(labels, preds)
    assert metrics.total_conflicts == 12
    assert len(preds) > 0

