"""Deterministic code-based comparison of numbers, dates, units, and scopes."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Quantity:
    """A parsed and unit-normalized value extracted from text."""

    value: float
    unit: str
    category: str  # duration, storage, rate, percent, currency, seats, date
    raw: str
    iso_date: date | None = None


@dataclass(frozen=True)
class ComparisonResult:
    """Outcome of comparing an authoritative policy value against a document value."""

    is_conflict: bool
    reason: str


_DURATION_FACTORS: dict[str, float] = {
    "minute": 1.0,
    "minutes": 1.0,
    "min": 1.0,
    "hour": 60.0,
    "hours": 60.0,
    "hr": 60.0,
    "day": 1440.0,
    "days": 1440.0,
    "week": 10080.0,
    "weeks": 10080.0,
    "month": 43200.0,
    "months": 43200.0,
}

_STORAGE_FACTORS: dict[str, float] = {
    "mb": 1.0 / 1024.0,
    "gb": 1.0,
    "tb": 1024.0,
}

_CURRENCY_RE = re.compile(r"\$(\d+(?:\.\d+)?)")
_PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_STORAGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(MB|GB|TB)\b", re.IGNORECASE)
_RATE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:requests?\s*(?:per|a)\s*minute|req/min|api\s+calls?\s*(?:per|a)\s*minute)",
    re.IGNORECASE,
)
_DURATION_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*[-\s]?(minutes?|mins?|hours?|hrs?|days?|weeks?|months?)\b",
    re.IGNORECASE,
)
_SEATS_RE = re.compile(
    r"(\d+)\s*\+?\s*(?:or\s+more\s+)?seats?\b|(?:teams?|accounts?)\s+of\s+(\d+)\s+or\s+more\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


def extract_quantities(text: str) -> list[Quantity]:
    """Extract and normalize all numeric, unit, and date quantities from text."""
    found: list[Quantity] = []

    for m in _CURRENCY_RE.finditer(text):
        found.append(Quantity(float(m.group(1)), "usd", "currency", m.group(0)))

    for m in _PERCENT_RE.finditer(text):
        found.append(Quantity(float(m.group(1)), "%", "percent", m.group(0)))

    for m in _STORAGE_RE.finditer(text):
        unit = m.group(2).lower()
        val = float(m.group(1)) * _STORAGE_FACTORS[unit]
        found.append(Quantity(val, "gb", "storage", m.group(0)))

    for m in _RATE_RE.finditer(text):
        found.append(Quantity(float(m.group(1)), "req/min", "rate", m.group(0)))

    for m in _DURATION_RE.finditer(text):
        unit = m.group(2).lower()
        factor = _DURATION_FACTORS.get(unit)
        if factor is not None:
            found.append(Quantity(float(m.group(1)) * factor, "minutes", "duration", m.group(0)))

    for m in _SEATS_RE.finditer(text):
        num = m.group(1) or m.group(2)
        if num:
            found.append(Quantity(float(num), "seats", "seats", m.group(0)))

    for m in _DATE_RE.finditer(text):
        try:
            parsed = date.fromisoformat(m.group(1))
        except ValueError:
            continue
        found.append(Quantity(float(parsed.toordinal()), "date", "date", m.group(0), iso_date=parsed))

    return found


def compare_quantities(expected: Quantity, observed: Quantity) -> ComparisonResult:
    """Compare two quantities in the same category deterministically."""
    if expected.category != observed.category:
        return ComparisonResult(False, f"incompatible categories: {expected.category} vs {observed.category}")

    if expected.category == "date" and expected.iso_date and observed.iso_date:
        if expected.iso_date != observed.iso_date:
            return ComparisonResult(
                True, f"date mismatch: doc has {observed.iso_date}, policy is {expected.iso_date}"
            )
        return ComparisonResult(False, "dates match")

    if abs(expected.value - observed.value) > 1e-6:
        return ComparisonResult(
            True,
            f"{expected.category} mismatch: doc has {observed.raw!r}, policy is {expected.raw!r}",
        )
    return ComparisonResult(False, f"{expected.category} matches")
