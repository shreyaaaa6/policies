"""Single LLM gateway with SQLite response caching.

All model calls in Ripple must go through this module.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=False)

Transport = Callable[[str, str], str]


def _make_cache_key(provider: str, model: str, system_prompt: str, user_prompt: str) -> str:
    payload = f"{provider}\n{model}\n{system_prompt}\n{user_prompt}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _call_openai_compatible(
    *, base_url: str | None, api_key: str, model: str, system_prompt: str, user_prompt: str
) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
    resp = client.chat.completions.create(
        model=model,
        temperature=0.0,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return resp.choices[0].message.content or ""


def _call_gemini(*, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=model,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.0,
        ),
    )
    return resp.text or ""


_DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "groq": "openai/gpt-oss-20b",
}


class LLMClient:
    """Provider-agnostic LLM client with deterministic SQLite caching."""

    def __init__(
        self,
        provider: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        cache_path: Path | str = ".ripple_cache.db",
        transport: Transport | None = None,
        rate_limit_retries: int = 2,
        retry_delay_seconds: float = 3.0,
    ) -> None:
        self.provider = (provider or os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
        self.api_key = (api_key or os.getenv("LLM_API_KEY") or "").strip()
        self.model = (
            model or os.getenv("LLM_MODEL") or _DEFAULT_MODELS.get(self.provider, "")
        ).strip()
        self.cache_path = Path(cache_path)
        self._transport = transport
        self.rate_limit_retries = rate_limit_retries
        self.retry_delay_seconds = retry_delay_seconds
        self._init_cache()

    def _init_cache(self) -> None:
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    response TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def _get_cached(self, key: str) -> str | None:
        with sqlite3.connect(self.cache_path) as conn:
            row = conn.execute(
                "SELECT response FROM llm_cache WHERE cache_key = ?", (key,)
            ).fetchone()
        return row[0] if row else None

    def _set_cached(self, key: str, response: str) -> None:
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO llm_cache (cache_key, provider, model, response)
                VALUES (?, ?, ?, ?)
                """,
                (key, self.provider, self.model, response),
            )

    def complete(self, system_prompt: str, user_prompt: str, *, use_cache: bool = True) -> str:
        """Return a completion for the given prompts, using cache when enabled."""
        key = _make_cache_key(self.provider, self.model, system_prompt, user_prompt)
        if use_cache:
            cached = self._get_cached(key)
            if cached is not None:
                return cached

        response = self._dispatch_safe(system_prompt, user_prompt)
        if use_cache:
            self._set_cached(key, response)
        return response

    def _dispatch_safe(self, system_prompt: str, user_prompt: str) -> str:
        for attempt in range(self.rate_limit_retries + 1):
            try:
                return self._dispatch(system_prompt, user_prompt)
            except RuntimeError:
                raise
            except Exception as exc:
                msg = str(exc).lower()
                if "429" in msg or "rate" in msg or "quota" in msg:
                    if attempt < self.rate_limit_retries:
                        time.sleep(self.retry_delay_seconds * (attempt + 1))
                        continue
                    raise RuntimeError(
                        f"API rate limit or quota reached for {self.provider} ({self.model}). "
                        "Wait briefly and retry."
                    ) from exc
                if "401" in msg or "403" in msg or "api_key" in msg or "unauthorized" in msg:
                    raise RuntimeError(
                        f"Authentication failed for {self.provider}. Check LLM_API_KEY in .env."
                    ) from exc
                raise RuntimeError(
                    f"LLM call failed for {self.provider} ({self.model}): {type(exc).__name__}"
                ) from exc
        raise RuntimeError("LLM call failed after retries.")

    def _dispatch(self, system_prompt: str, user_prompt: str) -> str:
        if self._transport is not None:
            return self._transport(system_prompt, user_prompt)

        if not self.api_key:
            raise RuntimeError(
                "LLM_API_KEY is not set. Add it to .env or pass api_key to LLMClient."
            )

        if self.provider == "gemini":
            return _call_gemini(
                api_key=self.api_key,
                model=self.model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        if self.provider == "openai":
            return _call_openai_compatible(
                base_url=None,
                api_key=self.api_key,
                model=self.model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        if self.provider == "groq":
            return _call_openai_compatible(
                base_url="https://api.groq.com/openai/v1",
                api_key=self.api_key,
                model=self.model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        raise ValueError(f"Unsupported LLM provider: {self.provider!r}")
