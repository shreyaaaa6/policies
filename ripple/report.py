"""Render idempotent Markdown PR comments for Ripple findings."""

from __future__ import annotations

from collections import Counter

from ripple.schema import Finding

STICKY_MARKER = "<!-- ripple-pr-check -->"


def render_pr_comment(findings: list[Finding]) -> str:
    """Render a Markdown PR comment with a sticky marker for idempotent updates."""
    if not findings:
        return (
            f"{STICKY_MARKER}\n"
            "## Ripple Policy Check\n\n"
            "No downstream policy conflicts detected for the changed files.\n"
        )

    counts = Counter(f.risk for f in findings)
    summary = (
        f"Found **{len(findings)}** potential downstream conflict(s) "
        f"(High: {counts.get('High', 0)}, "
        f"Medium: {counts.get('Medium', 0)}, "
        f"Low: {counts.get('Low', 0)})."
    )

    lines = [
        STICKY_MARKER,
        "## Ripple Policy Check",
        "",
        summary,
        "",
        "| Risk | File | Line | Owner | Reason |",
        "|---|---|---|---|---|",
    ]
    for f in findings:
        lines.append(f"| **{f.risk}** | `{f.file}` | {f.line} | {f.owner} | {f.reason} |")

    lines.extend(
        [
            "",
            "_Run `python -m ripple.cli audit` and `streamlit run app/review.py` locally to draft and approve fixes._",
        ]
    )
    return "\n".join(lines) + "\n"
