"""Tests for ripple.llm."""

from pathlib import Path

import pytest

from ripple.llm import LLMClient


def test_llm_client_caches_responses(tmp_path: Path) -> None:
    """Second identical call returns cached response without invoking transport."""
    calls = 0

    def fake_transport(system_prompt: str, user_prompt: str) -> str:
        nonlocal calls
        calls += 1
        return f"reply:{calls}"

    client = LLMClient(
        provider="mock",
        model="mock-v1",
        cache_path=tmp_path / "cache.db",
        transport=fake_transport,
    )

    first = client.complete("sys", "user")
    second = client.complete("sys", "user")
    assert first == "reply:1"
    assert second == "reply:1"
    assert calls == 1


def test_llm_client_requires_api_key_without_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing LLM_API_KEY raises a clear RuntimeError."""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    client = LLMClient(provider="gemini", api_key="", cache_path=tmp_path / "cache.db")
    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        client.complete("sys", "user", use_cache=False)


def test_llm_client_wraps_rate_limit_errors(tmp_path: Path) -> None:
    """Rate limit errors raise a clear RuntimeError without leaking keys."""

    def rate_limited(_s: str, _u: str) -> str:
        raise ValueError("Error 429: rate limit exceeded")

    client = LLMClient(
        provider="mock",
        model="mock-v1",
        cache_path=tmp_path / "cache.db",
        transport=rate_limited,
        rate_limit_retries=0,
    )
    with pytest.raises(RuntimeError, match="rate limit"):
        client.complete("sys", "user", use_cache=False)

