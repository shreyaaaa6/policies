"""Deterministic code-based comparison of numbers, dates, units, and ClaimStore claims."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from datetime import date

from ripple.schema import Claim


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


def detect_trap_or_scope(
    line_text: str,
    file_path: str,
    policy_scope: str = "all",
    section: str = "",
) -> str | None:
    """Return a skip reason if a line is a historical changelog, case study, or legacy scope."""
    lower_line = line_text.lower()
    lower_file = file_path.lower()

    if "changelog" in lower_file or _CHANGELOG_RE.search(line_text):
        return "historical changelog"
    if "case-study" in lower_file or "internal support team" in lower_line or "internal p1" in lower_line:
        return "customer case study"
    if "grandfathered" in lower_line or "legacy" in lower_file:
        return "grandfathered legacy scope"
    return None


def normalize_claim_scope(scope: str) -> str:
    """Normalize an extracted Claim.scope string to canonical tier/priority/all."""
    s = scope.strip().lower()
    if not s or s in {"all", "everyone", "all plans", "new workspaces", "all workspaces"}:
        return "all"
    for token in ("p1", "p2", "enterprise", "pro", "starter", "standard"):
        if token in s:
            return token
    return s


def _scopes_compatible(policy_scope: str, doc_scope: str) -> bool:
    if policy_scope == "all" or doc_scope == "all":
        return True
    return policy_scope == doc_scope


def _claim_to_quantity(claim: Claim) -> Quantity | None:
    """Parse a Claim's value + unit into a normalized Quantity."""
    text = normalize_paraphrases(f"{claim.value} {claim.unit}".strip())
    qtys = extract_quantities(text)
    if qtys:
        return qtys[0]
    if claim.value.replace(".", "", 1).isdigit():
        if claim.attribute == "seat_threshold":
            return Quantity(float(claim.value), "seats", "seats", claim.value)
        if claim.attribute == "percentage":
            return Quantity(float(claim.value), "%", "percent", f"{claim.value}%")
    return None


def find_changed_line_numbers(old_text: str, new_text: str) -> set[int]:
    """Return 1-based line numbers in new_text that were added or modified compared to old_text."""
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    changed: set[int] = set()
    for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if tag in {"replace", "insert"}:
            for line_no in range(j1 + 1, j2 + 1):
                changed.add(line_no)
    return changed


def filter_value_changed_claims(
    claims: list[Claim],
    old_text: str,
    new_text: str,
) -> list[Claim]:
    """Return only claims on changed lines whose value actually differs from the old text."""
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)

    changed_line_to_old_text: dict[int, str] = {}
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in {"replace", "insert"}:
            old_block = "\n".join(old_lines[i1:i2])
            for line_no in range(j1 + 1, j2 + 1):
                changed_line_to_old_text[line_no] = old_block

    kept: list[Claim] = []
    for c in claims:
        if c.line not in changed_line_to_old_text:
            continue
        old_block = changed_line_to_old_text[c.line]
        old_qtys = extract_quantities(normalize_paraphrases(old_block))
        new_qty = _claim_to_quantity(c)
        if new_qty is not None:
            same_value_in_old = any(
                oq.category == new_qty.category and abs(oq.value - new_qty.value) <= 1e-6
                for oq in old_qtys
            )
            if same_value_in_old:
                continue
        elif c.value and c.value.lower() in old_block.lower():
            continue
        kept.append(c)
    return kept


def compare_stored_claims(
    policy_claims: list[Claim],
    downstream_claims: list[Claim],
) -> list[tuple[Claim, Claim, str]]:
    """Compare stored policy Claims against downstream Claims using (subject, attribute, scope).

    Returns list of (policy_claim, downstream_claim, reason).
    Never emits a finding just because subject == 'other'. Only routes to 'Check manually'
    when a downstream claim has the same subject and attribute as a changed policy claim
    and its value or scope is unclear.
    """
    results: list[tuple[Claim, Claim, str]] = []

    for dc in downstream_claims:
        if detect_trap_or_scope(dc.quote, dc.file, policy_scope="all") is not None:
            continue
        if dc.subject == "other":
            continue

        dc_scope = normalize_claim_scope(dc.scope)
        dc_qty = _claim_to_quantity(dc)

        for pc in policy_claims:
            if pc.subject == "other":
                continue
            if pc.subject != dc.subject or pc.attribute != dc.attribute:
                continue

            pc_scope = normalize_claim_scope(pc.scope)
            if not _scopes_compatible(pc_scope, dc_scope):
                continue

            if dc_qty is None:
                results.append(
                    (pc, dc, f"Check manually: unclear value for {dc.subject} ({dc.value!r})")
                )
                continue

            pc_qty = _claim_to_quantity(pc)
            if pc_qty is None or pc_qty.category != dc_qty.category:
                continue

            cmp_res = compare_quantities(pc_qty, dc_qty)
            if cmp_res.is_conflict:
                results.append((pc, dc, cmp_res.reason))

    return results
