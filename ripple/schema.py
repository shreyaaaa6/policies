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


class Finding(BaseModel):
    """A detected policy conflict between a changed policy claim and a downstream document."""

    id: str = Field(..., min_length=1)
    changed_claim: str = Field(..., min_length=1)
    affected_claim: str = Field(..., min_length=1)
    file: str = Field(..., min_length=1)
    line: int = Field(..., ge=1)
    reason: str = Field(..., min_length=1)
    risk: str = Field(..., pattern="^(High|Medium|Low)$")
    risk_reason: str = Field(default="")
    owner: str = Field(..., min_length=1)
    proposed_edit: str = Field(default="")
    status: str = Field(default="pending", pattern="^(pending|approved|rejected|applied)$")


class AuditRecord(BaseModel):
    """Append-only audit log entry for a human review decision."""

    finding_id: str = Field(..., min_length=1)
    action: str = Field(..., pattern="^(approved|rejected|applied|restored)$")
    reviewer: str = Field(..., min_length=1)
    time: str = Field(..., min_length=1)
    old_text: str = Field(...)
    new_text: str = Field(...)

