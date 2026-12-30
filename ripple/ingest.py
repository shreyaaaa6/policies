"""Markdown ingestion that preserves exact 1-based line numbers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DocumentChunk:
    """A contiguous slice of a Markdown file with 1-based line numbers."""

    file: str
    start_line: int
    end_line: int
    lines: tuple[tuple[int, str], ...]

    @property
    def raw_text(self) -> str:
        """Return the unnumbered chunk text."""
        return "\n".join(text for _, text in self.lines)

    def numbered_text(self) -> str:
        """Return text prefixed with 1-based line numbers for extraction."""
        return "\n".join(f"{num}: {text}" for num, text in self.lines)


def split_markdown(content: str, file: str, max_lines: int = 80) -> list[DocumentChunk]:
    """Split Markdown content into heading-bounded chunks with 1-based line numbers."""
    raw_lines = content.splitlines()
    if not raw_lines:
        return []

    chunks: list[DocumentChunk] = []
    current: list[tuple[int, str]] = []

    for idx, line in enumerate(raw_lines, start=1):
        is_heading = line.lstrip().startswith("#")
        if current and ((is_heading and len(current) >= 5) or len(current) >= max_lines):
            chunks.append(
                DocumentChunk(
                    file=file,
                    start_line=current[0][0],
                    end_line=current[-1][0],
                    lines=tuple(current),
                )
            )
            current = []
        current.append((idx, line))

    if current:
        chunks.append(
            DocumentChunk(
                file=file,
                start_line=current[0][0],
                end_line=current[-1][0],
                lines=tuple(current),
            )
        )
    return chunks


def ingest_file(path: Path, root: Path, max_lines: int = 80) -> list[DocumentChunk]:
    """Read a single Markdown file and return its line-numbered chunks."""
    rel_path = path.resolve().relative_to(root.resolve()).as_posix()
    content = path.read_text(encoding="utf-8")
    return split_markdown(content, file=rel_path, max_lines=max_lines)


def ingest_directory(root: Path, max_lines: int = 80) -> list[DocumentChunk]:
    """Recursively ingest all Markdown files under root, sorted by relative path."""
    chunks: list[DocumentChunk] = []
    for path in sorted(root.rglob("*.md")):
        chunks.extend(ingest_file(path, root=root, max_lines=max_lines))
    return chunks
