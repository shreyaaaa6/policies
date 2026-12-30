"""Evaluation metrics (Precision, Recall, Trap rate) for Ripple."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LabelItem:
    """A single labelled conflict or non-conflict trap/scope item."""

    id: str
    change: str
    file: str
    line: int
    type: str
    expected: str  # "conflict" or "no_conflict"


@dataclass(frozen=True)
class PredictedFlag:
    """A predicted conflict location emitted by a baseline or engine."""

    file: str
    line: int
    change: str = ""
    reason: str = ""


@dataclass(frozen=True)
class EvalMetrics:
    """Raw counts and rates computed against a label set."""

    tp: int
    fp: int
    fn: int
    total_conflicts: int
    fp_traps: int
    total_traps: int
    precision: float
    recall: float
    trap_rate: float


def load_labels(path: Path) -> list[LabelItem]:
    """Load JSONL evaluation labels from path."""
    items: list[LabelItem] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        data = json.loads(line)
        items.append(
            LabelItem(
                id=data["id"],
                change=data["change"],
                file=data["file"],
                line=int(data["line"]),
                type=data["type"],
                expected=data["expected"],
            )
        )
    return items


def _matches(pred: PredictedFlag, label: LabelItem, line_tolerance: int) -> bool:
    if pred.file != label.file:
        return False
    if abs(pred.line - label.line) > line_tolerance:
        return False
    if pred.change and pred.change != label.change:
        return False
    return True


def evaluate(
    labels: list[LabelItem],
    predictions: list[PredictedFlag],
    *,
    line_tolerance: int = 0,
) -> EvalMetrics:
    """Compute Precision, Recall, and Trap rate with raw counts."""
    conflicts = [lbl for lbl in labels if lbl.expected == "conflict"]
    traps = [lbl for lbl in labels if lbl.expected == "no_conflict"]

    matched_conflicts: set[str] = set()
    matched_traps: set[str] = set()
    fp = 0

    for pred in predictions:
        hit_conflict = next(
            (c for c in conflicts if _matches(pred, c, line_tolerance)),
            None,
        )
        if hit_conflict is not None:
            matched_conflicts.add(hit_conflict.id)
            continue

        hit_trap = next(
            (t for t in traps if _matches(pred, t, line_tolerance)),
            None,
        )
        if hit_trap is not None:
            matched_traps.add(hit_trap.id)
            fp += 1
            continue

        fp += 1

    tp = len(matched_conflicts)
    fn = len(conflicts) - tp
    fp_traps = len(matched_traps)
    total_traps = len(traps)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / len(conflicts) if conflicts else 0.0
    trap_rate = fp_traps / total_traps if total_traps > 0 else 0.0

    return EvalMetrics(
        tp=tp,
        fp=fp,
        fn=fn,
        total_conflicts=len(conflicts),
        fp_traps=fp_traps,
        total_traps=total_traps,
        precision=precision,
        recall=recall,
        trap_rate=trap_rate,
    )
