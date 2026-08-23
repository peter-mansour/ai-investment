"""Quant scoring — heuristic threshold-based, scoring_version='mvp_heuristic_v1'.

Pure deterministic functions. No DB or network calls.
All factor scores: 0–100. Missing inputs → NULL (never zeroed).
Composite: Growth 25%, Quality 25%, Financial Health 20%, Valuation 20%, Momentum 10%.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


SCORING_VERSION = "mvp_heuristic_v1"

WEIGHTS = {
    "growth": 0.25,
    "quality": 0.25,
    "financial_health": 0.20,
    "valuation": 0.20,
    "momentum": 0.10,
}


@dataclass
class QuantInput:
    # Growth
    revenue_growth: float | None = None      # decimal e.g. 0.12 = 12%
    fcf_growth: float | None = None

    # Quality
    roic: float | None = None               # decimal e.g. 0.20 = 20%
    operating_margin: float | None = None

    # Financial Health
    debt_equity: float | None = None

    # Valuation
    pe: float | None = None
    fcf_yield: float | None = None          # decimal e.g. 0.05 = 5%

    # Momentum
    momentum50d: float | None = None        # decimal e.g. 0.08 = 8%
    price_vs_sma200: float | None = None    # decimal e.g. 0.05 = 5% above SMA200


@dataclass
class QuantResult:
    growth_score: float | None
    quality_score: float | None
    financial_health_score: float | None
    valuation_score: float | None
    momentum_score: float | None
    composite_score: float | None
    data_coverage: float          # 0.0–1.0
    scoring_version: str = SCORING_VERSION
    factor_inputs: dict = field(default_factory=dict)


# ── Threshold tables ─────────────────────────────────────────────────────────

def _score_revenue_growth(v: float) -> float:
    if v > 0.25:  return 100
    if v > 0.15:  return 80
    if v > 0.08:  return 60
    if v > 0.00:  return 40
    return 20


def _score_fcf_growth(v: float) -> float:
    if v > 0.20:  return 100
    if v > 0.10:  return 80
    if v > 0.00:  return 60
    if v > -0.10: return 40
    return 20


def _score_roic(v: float) -> float:
    if v > 0.20:  return 100
    if v > 0.15:  return 80
    if v > 0.10:  return 60
    if v > 0.05:  return 40
    return 20


def _score_operating_margin(v: float) -> float:
    if v > 0.25:  return 100
    if v > 0.15:  return 80
    if v > 0.08:  return 60
    if v > 0.00:  return 40
    return 20


def _score_debt_equity(v: float) -> float:
    """Lower D/E is better."""
    if v < 0.25:  return 100
    if v < 0.50:  return 80
    if v < 1.00:  return 60
    if v < 2.00:  return 40
    return 20


def _score_pe(v: float) -> float:
    """Lower P/E is better (value)."""
    if v < 10:    return 100
    if v < 15:    return 80
    if v < 25:    return 60
    if v < 40:    return 40
    return 20


def _score_fcf_yield(v: float) -> float:
    """Higher FCF yield is better."""
    if v > 0.08:  return 100
    if v > 0.05:  return 80
    if v > 0.03:  return 60
    if v > 0.01:  return 40
    return 20


def _score_momentum50d(v: float) -> float:
    if v > 0.10:  return 100
    if v > 0.05:  return 80
    if v > 0.00:  return 60
    if v > -0.05: return 40
    return 20


def _score_price_vs_sma200(v: float) -> float:
    if v > 0.10:  return 100
    if v > 0.00:  return 75
    if v > -0.05: return 50
    return 20


# ── Factor scorers ───────────────────────────────────────────────────────────

def _avg(scores: list[float | None]) -> float | None:
    valid = [s for s in scores if s is not None]
    if not valid:
        return None
    return sum(valid) / len(valid)


def score_growth(inp: QuantInput) -> float | None:
    parts: list[float | None] = [
        _score_revenue_growth(inp.revenue_growth) if inp.revenue_growth is not None else None,
        _score_fcf_growth(inp.fcf_growth) if inp.fcf_growth is not None else None,
    ]
    return _avg(parts)


def score_quality(inp: QuantInput) -> float | None:
    parts: list[float | None] = [
        _score_roic(inp.roic) if inp.roic is not None else None,
        _score_operating_margin(inp.operating_margin) if inp.operating_margin is not None else None,
    ]
    return _avg(parts)


def score_financial_health(inp: QuantInput) -> float | None:
    if inp.debt_equity is None:
        return None
    return _score_debt_equity(inp.debt_equity)


def score_valuation(inp: QuantInput) -> float | None:
    parts: list[float | None] = [
        _score_pe(inp.pe) if inp.pe is not None else None,
        _score_fcf_yield(inp.fcf_yield) if inp.fcf_yield is not None else None,
    ]
    return _avg(parts)


def score_momentum(inp: QuantInput) -> float | None:
    parts: list[float | None] = [
        _score_momentum50d(inp.momentum50d) if inp.momentum50d is not None else None,
        _score_price_vs_sma200(inp.price_vs_sma200) if inp.price_vs_sma200 is not None else None,
    ]
    return _avg(parts)


# ── Composite ────────────────────────────────────────────────────────────────

def calculate_quant_score(inp: QuantInput) -> QuantResult:
    """Entry point — returns fully populated QuantResult."""
    factors = {
        "growth": score_growth(inp),
        "quality": score_quality(inp),
        "financial_health": score_financial_health(inp),
        "valuation": score_valuation(inp),
        "momentum": score_momentum(inp),
    }

    # Weighted composite — only include factors that have data
    weighted_sum = 0.0
    weight_sum = 0.0
    for name, score in factors.items():
        if score is not None:
            w = WEIGHTS[name]
            weighted_sum += score * w
            weight_sum += w

    composite = (weighted_sum / weight_sum) if weight_sum > 0 else None
    coverage = weight_sum / sum(WEIGHTS.values())

    return QuantResult(
        growth_score=factors["growth"],
        quality_score=factors["quality"],
        financial_health_score=factors["financial_health"],
        valuation_score=factors["valuation"],
        momentum_score=factors["momentum"],
        composite_score=composite,
        data_coverage=coverage,
        factor_inputs={
            "revenue_growth": inp.revenue_growth,
            "fcf_growth": inp.fcf_growth,
            "roic": inp.roic,
            "operating_margin": inp.operating_margin,
            "debt_equity": inp.debt_equity,
            "pe": inp.pe,
            "fcf_yield": inp.fcf_yield,
            "momentum50d": inp.momentum50d,
            "price_vs_sma200": inp.price_vs_sma200,
        },
    )
