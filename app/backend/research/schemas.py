"""MVP AI output schema — Pydantic models for structured Gemini output."""
from __future__ import annotations

from pydantic import BaseModel, Field


class ResearchEvidenceItem(BaseModel):
    filing_id: int
    chunk_id: int
    claim: str


class ResearchReport(BaseModel):
    thesis: str
    bull_case: list[str]
    bear_case: list[str]
    risks: list[str]
    catalysts: list[str]
    financial_assessment: str
    quant_assessment: str
    uncertainty: list[str] = Field(
        default_factory=list,
        description="Qualitative factors the AI cannot resolve — missing data, conflicting signals, etc.",
    )
    evidence: list[ResearchEvidenceItem] = Field(default_factory=list)
