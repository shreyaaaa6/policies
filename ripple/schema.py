"""Data models for Ripple claims, findings, and audit records."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Claim(BaseModel):
    """A single verifiable policy or factual claim extracted from a document."""

    id: str = Field(..., min_length=1, description="Deterministic or unique claim ID.")
    subject: str = Field(..., min_length=1, description="Entity or feature the claim is about.")
    attribute: str = Field(..., min_length=1, description="Specific property being stated.")
    value: str = Field(..., min_length=1, description="Claimed value as a normalized string.")
    unit: str = Field(default="", description="Unit of measurement, if any (e.g. days, GB, %).")
    scope: str = Field(default="all", description="Who or what the claim applies to (e.g. Standard, Enterprise).")
    conditions: str = Field(default="", description="Qualifiers or preconditions for the claim.")
    file: str = Field(..., min_length=1, description="POSIX-style relative path to the source document.")
    line: int = Field(..., ge=1, description="1-based line number in the source document.")
    quote: str = Field(..., min_length=1, description="Exact quote from the source document.")
