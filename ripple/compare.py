"""Deterministic code-based comparison of numbers, dates, units, and scopes."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ripple.eval import PredictedFlag
from ripple.match import CandidateLine, collect_candidate_lines, retrieve_candidates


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


_WORD_NUMBERS: dict[str, str] = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "twelve": "12",
    "twenty-four": "24",
}

_CHANGELOG_RE = re.compile(r"\bfrom\s+\$?\d+.*?\bto\s+\$?\d+", re.IGNORECASE)


def normalize_paraphrases(text: str) -> str:
    """Normalize common word-numbers and paraphrased units before quantity extraction."""
    out = text
    out = re.sub(r"\ba\s+month\b", "1 month", out, flags=re.IGNORECASE)
    out = re.sub(r"\bper\s+user\s+each\s+month\b", "/seat/month", out, flags=re.IGNORECASE)
    for word, digit in _WORD_NUMBERS.items():
        out = re.sub(rf"\b{re.escape(word)}\b(?=[-\s])", digit, out, flags=re.IGNORECASE)
    return out


def detect_trap_or_scope(line_text: str, file_path: str, policy_scope: str = "all") -> str | None:
    """Return a skip reason if a line is a trap or belongs to a different scope."""
    lower_line = line_text.lower()
    lower_file = file_path.lower()

    if "changelog" in lower_file or _CHANGELOG_RE.search(line_text):
        return "historical changelog"
    if "case-study" in lower_file or "internal support team" in lower_line or "internal p1" in lower_line:
        return "customer case study"
    if "grandfathered" in lower_line or "legacy" in lower_file:
        return "grandfathered legacy scope"
    if policy_scope == "standard" and ("enterprise" in lower_line or "enterprise" in lower_file):
        return "enterprise scope variant"
    if "audit logs" in lower_line or "backup snapshots" in lower_line or "soc 2" in lower_line:
        return "unrelated security/audit object"
    return None


@dataclass(frozen=True)
class ChangeSpec:
    """Parsed representation of a policy change description."""

    change: str
    query: str
    new_quantity: Quantity
    scope: str = "all"


def parse_change_spec(change: str) -> ChangeSpec | None:
    """Parse a change string like 'refund window 30 to 14 days' into query + new Quantity."""
    lowered = change.lower()
    scope = "standard" if any(k in lowered for k in ("refund", "starter", "pro", "standard api")) else "all"

    # Extract the target value after 'to' when present
    if " to " in lowered:
        before_to, after_to = lowered.split(" to ", maxsplit=1)
        # Keep unit context from the full string if after_to lacks one
        quantities = extract_quantities(after_to)
        if not quantities:
            # e.g., "starter price $15 to $19 per seat" or "pro storage 25 GB to 50 GB"
            quantities = extract_quantities(lowered)
            new_qty = quantities[-1] if quantities else None
        else:
            new_qty = quantities[0]
        # Build topic query without numbers
        topic = re.sub(r"\$?\d+(?:\.\d+)?\+?", "", before_to).strip()
    else:
        quantities = extract_quantities(lowered)
        new_qty = quantities[-1] if quantities else None
        topic = lowered

    if new_qty is None:
        return None

    # Expand topic with domain synonyms so TF-IDF retrieves paraphrases cleanly
    expansions: list[str] = [topic]
    if "refund" in lowered:
        expansions.append("money-back guarantee purchase month days")
    if "trial" in lowered:
        expansions.append("free trial week days")
    if "starter" in lowered or "price" in lowered:
        expansions.append("starter plan user seat month")
    if "onboarding" in lowered:
        expansions.append("onboarding teams seats five ten")
    if "uptime" in lowered:
        expansions.append("pro monthly uptime guarantee")
    if "p1" in lowered:
        expansions.append("p1 critical outages respond")
    if "storage" in lowered:
        expansions.append("pro storage seat attachment")
    if "api" in lowered:
        expansions.append("standard workspaces requests api calls minute")
    if "retention" in lowered:
        expansions.append("deleted workspace data retained soft-delete months days")
    if "session" in lowered:
        expansions.append("admin sessions timeout hours")
    if "webhook" in lowered:
        expansions.append("webhook retries delivery hours")

    return ChangeSpec(
        change=change,
        query=" ".join(expansions),
        new_quantity=new_qty,
        scope=scope,
    )


def _has_topic_match(change_lower: str, line_lower: str) -> bool:
    """Ensure the candidate line is actually about the policy topic, not an unrelated number."""
    topic_groups: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
        (("refund",), ("refund", "money-back")),
        (("trial",), ("trial",)),
        (("starter",), ("starter",)),
        (("uptime",), ("uptime",)),
        (("p1",), ("p1", "critical", "outage")),
        (("storage",), ("storage", "attachment")),
        (("onboarding",), ("onboarding", "1-on-1")),
        (("api", "rate"), ("api", "rate limit", "requests")),
        (("retention",), ("retained", "retention", "soft-delete", "keeps your data")),
        (("session",), ("session", "timeout")),
        (("webhook",), ("webhook",)),
    ]
    for change_keys, line_keys in topic_groups:
        if any(k in change_lower for k in change_keys):
            if not any(lk in line_lower for lk in line_keys):
                return False
    # For storage, also require 'seat' or 'pro' so attachment upload size limits aren't confused
    if "storage" in change_lower and "seat" not in line_lower and "pro" not in line_lower:
        return False
    return True


def find_conflicts_for_change(
    change: str,
    candidates: list[CandidateLine],
    *,
    top_k: int = 25,
    min_score: float = 0.04,
) -> list[PredictedFlag]:
    """Retrieve candidate lines and compare quantities in code, filtering traps and scopes."""
    spec = parse_change_spec(change)
    if spec is None:
        return []

    ranked = retrieve_candidates(spec.query, candidates, top_k=top_k, min_score=min_score)
    flags: list[PredictedFlag] = []
    change_lower = change.lower()

    for cand, _score in ranked:
        if detect_trap_or_scope(cand.text, cand.file, policy_scope=spec.scope) is not None:
            continue
        if not _has_topic_match(change_lower, cand.text.lower()):
            continue

        normalized = normalize_paraphrases(cand.text)
        doc_quantities = extract_quantities(normalized)
        for dq in doc_quantities:
            if dq.category != spec.new_quantity.category:
                continue
            # Avoid comparing unrelated tier storage/uptime on the wrong line
            if spec.scope == "standard" and "pro" in spec.change.lower() and "enterprise" in cand.text.lower():
                continue
            res = compare_quantities(spec.new_quantity, dq)
            if res.is_conflict:
                flags.append(
                    PredictedFlag(
                        file=cand.file,
                        line=cand.line,
                        change=change,
                        reason=res.reason,
                    )
                )
                break

    return flags


def run_engine(docs_root: Path, changes: list[str]) -> list[PredictedFlag]:
    """Run Ripple's retrieval + deterministic comparison engine for a list of changes."""
    candidates = collect_candidate_lines(docs_root, exclude_policies=True)
    seen: set[str] = set()
    flags: list[PredictedFlag] = []
    for ch in changes:
        if ch in seen:
            continue
        seen.add(ch)
        flags.extend(find_conflicts_for_change(ch, candidates))
    return flags
