"""Candidate retrieval using vector embeddings and cosine similarity."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ripple.schema import Claim


class TextEmbedder(Protocol):
    """Protocol for text embedding backends."""

    def embed_corpus(self, texts: list[str]) -> np.ndarray:
        """Fit/encode a list of corpus texts into a 2D matrix."""

    def embed_query(self, text: str) -> np.ndarray:
        """Encode a single query into a 2D (1, D) matrix."""


class TfidfEmbedder:
    """Fast, offline TF-IDF n-gram embedder using scikit-learn."""

    def __init__(self) -> None:
        self._vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            lowercase=True,
            sublinear_tf=True,
        )

    def embed_corpus(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=float)
        return self._vectorizer.fit_transform(texts).toarray()

    def embed_query(self, text: str) -> np.ndarray:
        return self._vectorizer.transform([text]).toarray()


class DenseEmbedder:
    """Optional sentence-transformers dense embedder."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)

    def embed_corpus(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=float)
        return np.asarray(self._model.encode(texts, normalize_embeddings=True))

    def embed_query(self, text: str) -> np.ndarray:
        return np.asarray(self._model.encode([text], normalize_embeddings=True))


@dataclass(frozen=True)
class CandidateLine:
    """A single line from a non-policy document eligible for conflict checking."""

    file: str
    line: int
    text: str
    section: str = ""


def collect_candidate_lines(docs_root: Path, *, exclude_policies: bool = True) -> list[CandidateLine]:
    """Read all non-empty Markdown lines under docs_root with their nearest heading."""
    candidates: list[CandidateLine] = []
    for path in sorted(docs_root.rglob("*.md")):
        rel = path.resolve().relative_to(docs_root.resolve()).as_posix()
        if exclude_policies and rel.startswith("policies/"):
            continue
        current_section = ""
        for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                current_section = stripped
                if not any(ch.isdigit() for ch in stripped):
                    continue
            candidates.append(CandidateLine(file=rel, line=idx, text=stripped, section=current_section))
    return candidates


def retrieve_candidates(
    query: str,
    candidates: list[CandidateLine],
    *,
    top_k: int = 12,
    min_score: float = 0.05,
    embedder: TextEmbedder | None = None,
) -> list[tuple[CandidateLine, float]]:
    """Return top-k candidate lines ranked by cosine similarity to query."""
    if not candidates:
        return []
    backend = embedder or TfidfEmbedder()
    corpus_vecs = backend.embed_corpus([c.text for c in candidates])
    query_vec = backend.embed_query(query)
    scores = cosine_similarity(query_vec, corpus_vecs)[0]

    ranked = sorted(
        ((candidates[i], float(scores[i])) for i in range(len(candidates)) if scores[i] >= min_score),
        key=lambda pair: pair[1],
        reverse=True,
    )
    return ranked[:top_k]


def retrieve_claim_candidates(
    query_claim: Claim,
    claims: list[Claim],
    *,
    top_k: int = 10,
    min_score: float = 0.08,
    embedder: TextEmbedder | None = None,
) -> list[tuple[Claim, float]]:
    """Return top-k Claims from the index ranked by similarity to query_claim."""
    others = [c for c in claims if c.id != query_claim.id]
    if not others:
        return []
    backend = embedder or TfidfEmbedder()
    corpus_texts = [f"{c.subject} {c.attribute} {c.scope} {c.quote}" for c in others]
    query_text = f"{query_claim.subject} {query_claim.attribute} {query_claim.scope} {query_claim.quote}"
    corpus_vecs = backend.embed_corpus(corpus_texts)
    query_vec = backend.embed_query(query_text)
    scores = cosine_similarity(query_vec, corpus_vecs)[0]

    ranked = sorted(
        ((others[i], float(scores[i])) for i in range(len(others)) if scores[i] >= min_score),
        key=lambda pair: pair[1],
        reverse=True,
    )
    return ranked[:top_k]
