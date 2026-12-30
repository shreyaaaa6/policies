"""Tests for ripple.ingest."""

from pathlib import Path

from ripple.ingest import ingest_directory, split_markdown


def test_split_markdown_preserves_line_numbers() -> None:
    """Line numbers remain 1-based and continuous across heading splits."""
    md = "\n".join(
        [
            "# Title",
            "Intro line 2",
            "Line 3",
            "Line 4",
            "Line 5",
            "## Next Section",
            "Section body",
        ]
    )
    chunks = split_markdown(md, file="policies/test.md")
    assert len(chunks) == 2
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 5
    assert chunks[1].start_line == 6
    assert chunks[1].end_line == 7
    assert "6: ## Next Section" in chunks[1].numbered_text()


def test_ingest_directory_reads_data_docs() -> None:
    """All 24 Markdown files in data/docs ingest cleanly with POSIX relative paths."""
    docs_root = Path(__file__).resolve().parent.parent / "data" / "docs"
    chunks = ingest_directory(docs_root)
    files = {chunk.file for chunk in chunks}
    assert len(files) == 24
    assert "policies/refund-policy.md" in files
    assert "support/refund-howto.md" in files
