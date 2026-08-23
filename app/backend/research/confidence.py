"""Deterministic Research Confidence calculator — spec §24a.

The AI MUST NOT self-report confidence. This module calculates it after the
Gemini response is received, from measurable properties of the output and
the input context.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timezone


@dataclass
class ConfidenceInput:
    """All inputs needed to calculate research confidence."""

    # AI output
    bull_case: list[str]
    bear_case: list[str]
    risks: list[str]
    catalysts: list[str]
    evidence_items: list[dict]  # each: {filing_id, chunk_id, claim}

    # Source context
    has_10k_chunks: bool
    has_10q_chunks: bool
    total_filing_chunks: int
    num_metrics: int  # count of non-null financial metrics

    # Freshness
    most_recent_filing_date: date | None

    # Quant
    quant_composite: float | None


@dataclass
class ConfidenceResult:
    """Calculated confidence with component breakdown."""

    evidence_quality: float      # 0–100
    evidence_coverage: float     # 0–100
    source_quality: float        # 0–100
    data_freshness: float        # 0–100
    analysis_consistency: float  # 0–100
    research_confidence: float   # 0.0–1.0 composite


def _evidence_quality(evidence_items: list[dict]) -> float:
    """Score evidence quality based on source tier and claim strength.

    All items come from SEC filing chunks (10-K / 10-Q), so tier = 100.
    Claim type defaults to paraphrase (×0.8) since the AI paraphrases.
    """
    if not evidence_items:
        return 0.0
    # All evidence in the MVP comes from SEC primary filings → tier 100
    tier = 100
    claim_multiplier = 0.8  # paraphrase / contextual
    item_score = tier * claim_multiplier  # = 80
    return item_score  # every item scores the same; mean = same value


def _evidence_coverage(evidence_items: list[dict], report_data: dict) -> float:
    """Fraction of major claims that have an evidence citation."""
    total_claims = (
        len(report_data.get("bull_case", []))
        + len(report_data.get("bear_case", []))
        + len(report_data.get("risks", []))
        + len(report_data.get("catalysts", []))
    )
    if total_claims == 0:
        return 0.0
    covered = len(evidence_items)
    return min(covered / total_claims, 1.0) * 100


def _source_quality(
    has_10k: bool,
    has_10q: bool,
    num_metrics: int,
    total_chunks: int,
) -> float:
    """Score the quality of input data sources (max 100)."""
    score = 0
    if has_10k:
        score += 40
    if has_10q:
        score += 30
    if num_metrics >= 8:
        score += 20
    if total_chunks >= 20:
        score += 10
    return float(min(score, 100))


def _data_freshness(most_recent_filing_date: date | None) -> float:
    """Penalise stale filing data."""
    if most_recent_filing_date is None:
        return 0.0
    today = datetime.now(timezone.utc).date()
    age_days = (today - most_recent_filing_date).days
    if age_days < 90:
        return 100.0
    elif age_days < 180:
        return 70.0
    elif age_days < 365:
        return 40.0
    else:
        return 10.0


def _analysis_consistency(
    quant_composite: float | None,
    bull_count: int,
    bear_count: int,
) -> float:
    """Penalise contradictions between AI tone and quant score."""
    if quant_composite is None:
        return 80.0  # neutral, no quant to contradict
    if quant_composite >= 70:
        return 100.0 if bull_count > bear_count else 40.0
    elif quant_composite < 45:
        return 100.0 if bear_count > bull_count else 40.0
    else:
        return 80.0  # neutral band (45–70), no penalty


def calculate_confidence(inp: ConfidenceInput) -> ConfidenceResult:
    """Calculate all five components and the composite confidence score."""
    report_data = {
        "bull_case": inp.bull_case,
        "bear_case": inp.bear_case,
        "risks": inp.risks,
        "catalysts": inp.catalysts,
    }

    eq = _evidence_quality(inp.evidence_items)
    ec = _evidence_coverage(inp.evidence_items, report_data)
    sq = _source_quality(
        inp.has_10k_chunks,
        inp.has_10q_chunks,
        inp.num_metrics,
        inp.total_filing_chunks,
    )
    df = _data_freshness(inp.most_recent_filing_date)
    ac = _analysis_consistency(
        inp.quant_composite,
        len(inp.bull_case),
        len(inp.bear_case),
    )

    composite = (
        eq * 0.30
        + ec * 0.25
        + sq * 0.20
        + df * 0.15
        + ac * 0.10
    ) / 100

    return ConfidenceResult(
        evidence_quality=round(eq, 2),
        evidence_coverage=round(ec, 2),
        source_quality=round(sq, 2),
        data_freshness=round(df, 2),
        analysis_consistency=round(ac, 2),
        research_confidence=round(composite, 4),
    )
