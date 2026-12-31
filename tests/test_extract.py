"""Tests for ripple.extract, especially rejecting fabricated quotes."""

import json
from pathlib import Path

from ripple.extract import extract_claims_from_chunk
from ripple.ingest import split_markdown
from ripple.llm import LLMClient


def test_extract_rejects_quotes_missing_from_source(tmp_path: Path) -> None:
    """Claims whose quote does not appear verbatim in the source are rejected."""
    md = "# Refund Policy\n\nStandard plans have a 14-day refund window.\n"
    chunk = split_markdown(md, file="policies/refund-policy.md")[0]

    payload = json.dumps(
        [
            {
                "subject": "refund window",
                "attribute": "duration",
                "value": "14",
                "unit": "days",
                "scope": "Standard plans",
                "conditions": "",
                "line": 3,
                "quote": "Standard plans have a 14-day refund window.",
            },
            {
                "subject": "refund window",
                "attribute": "duration",
                "value": "99",
                "unit": "days",
                "scope": "Standard plans",
                "conditions": "",
                "line": 3,
                "quote": "This sentence was hallucinated by the model.",
            },
        ]
    )

    llm = LLMClient(
        provider="mock",
        model="mock-v1",
        cache_path=tmp_path / "cache.db",
        transport=lambda _s, _u: payload,
    )

    result = extract_claims_from_chunk(chunk, llm)
    assert len(result.claims) == 1
    assert result.rejected_count == 1
    assert result.claims[0].value == "14"
    assert result.claims[0].line == 3


def test_extract_corrects_wrong_line_number_when_quote_exists(tmp_path: Path) -> None:
    """If the model gives the wrong line number, verified_line resolves the true line."""
    md = "# Pricing\n\nStarter is $19/seat/month.\n"
    chunk = split_markdown(md, file="policies/pricing-policy.md")[0]

    payload = json.dumps(
        [
            {
                "subject": "starter plan",
                "attribute": "price",
                "value": "$19",
                "unit": "per seat/month",
                "scope": "Starter",
                "conditions": "",
                "line": 1,
                "quote": "Starter is $19/seat/month.",
            }
        ]
    )

    llm = LLMClient(
        provider="mock",
        model="mock-v1",
        cache_path=tmp_path / "cache.db",
        transport=lambda _s, _u: payload,
    )

    result = extract_claims_from_chunk(chunk, llm)
    assert len(result.claims) == 1
    assert result.claims[0].line == 3


def test_extract_strips_exact_line_number_prefix_only(tmp_path: Path) -> None:
    """Exact 'N: ' prefix from numbered_text() is stripped, while unverified text is still rejected."""
    md = "# Refund\n\n- Enterprise customers have a 30-day refund window.\n"
    chunk = split_markdown(md, file="policies/refund-policy.md")[0]

    payload = json.dumps(
        [
            {
                "subject": "refund_window",
                "attribute": "duration",
                "value": "30",
                "unit": "days",
                "scope": "Enterprise",
                "conditions": "",
                "line": 3,
                "quote": "3: - Enterprise customers have a 30-day refund window.",
            },
            {
                "subject": "refund_window",
                "attribute": "duration",
                "value": "30",
                "unit": "days",
                "scope": "Enterprise",
                "conditions": "",
                "line": 3,
                "quote": "3: - Altered quote that does not exist.",
            },
        ]
    )

    llm = LLMClient(
        provider="mock",
        model="mock-v1",
        cache_path=tmp_path / "cache.db",
        transport=lambda _s, _u: payload,
    )

    result = extract_claims_from_chunk(chunk, llm)
    assert len(result.claims) == 1
    assert result.claims[0].quote == "- Enterprise customers have a 30-day refund window."
    assert result.rejected_count == 1
    assert len(result.rejected_details) == 1


def test_extract_retries_once_on_malformed_json(tmp_path: Path) -> None:
    """Malformed JSON triggers one retry and recovers valid claims."""
    md = "# Trial\n\nEvery new workspace starts with a 14-day free trial.\n"
    chunk = split_markdown(md, file="policies/pricing-policy.md")[0]
    calls = 0

    def flaky_transport(_s: str, _u: str) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "not valid json"
        return json.dumps(
            [
                {
                    "subject": "free_trial",
                    "attribute": "duration",
                    "value": "14",
                    "unit": "days",
                    "scope": "all",
                    "conditions": "",
                    "line": 3,
                    "quote": "Every new workspace starts with a 14-day free trial.",
                }
            ]
        )

    llm = LLMClient(
        provider="mock",
        model="mock-v1",
        cache_path=tmp_path / "cache.db",
        transport=flaky_transport,
    )
    result = extract_claims_from_chunk(chunk, llm)
    assert calls == 2
    assert len(result.claims) == 1
    assert result.rejected_count == 0


