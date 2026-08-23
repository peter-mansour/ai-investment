"""Research context builder — assembles all inputs for the AI prompt."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date

logger = logging.getLogger(__name__)

PROMPT_VERSION = "mvp_v1"

SYSTEM_PROMPT = """\
You are an institutional investment research analyst. You will receive structured data about a company and produce a detailed investment research report.

MANDATORY RULES:
1. Use the supplied quantitative values as authoritative. Do not recalculate them.
2. Do not invent financial numbers not provided in the context.
3. Every filing-derived claim MUST reference a supplied evidence chunk via its filing_id and chunk_id.
4. If information is unavailable, say so explicitly — do not speculate.
5. Confidence must be a float between 0.0 and 1.0.
6. Respond ONLY with valid JSON matching the schema exactly. No markdown, no preamble.

OUTPUT SCHEMA (JSON):
{
  "thesis": "string — one-paragraph investment thesis",
  "bull_case": ["string", ...],
  "bear_case": ["string", ...],
  "risks": ["string", ...],
  "catalysts": ["string", ...],
  "financial_assessment": "string — paragraph assessing the financial metrics",
  "quant_assessment": "string — paragraph assessing the quant score and factors",
  "confidence": 0.0-1.0,
  "evidence": [{"filing_id": int, "chunk_id": int, "claim": "string"}, ...]
}
"""


@dataclass
class ResearchContext:
    ticker: str
    company_name: str
    sector: str | None
    industry: str | None
    current_price: float | None
    price_date: date | None
    metrics: dict
    technicals: dict
    quant_score: dict | None
    filing_chunks: list[dict]   # [{id, filing_id, section, text}, ...]
    prompt_version: str = PROMPT_VERSION


def build_user_prompt(ctx: ResearchContext) -> str:
    """Assemble the user prompt from the research context."""
    lines = [
        f"# Investment Research Context: {ctx.ticker} — {ctx.company_name}",
        f"Sector: {ctx.sector or 'N/A'}  |  Industry: {ctx.industry or 'N/A'}",
        "",
        f"## Current Price",
        f"${ctx.current_price:.2f} as of {ctx.price_date}" if ctx.current_price else "Price: N/A",
        "",
        "## Quantitative Score",
    ]

    if ctx.quant_score:
        qs = ctx.quant_score
        lines += [
            f"Composite Score: {_fmt(qs.get('composite'))} (version: {qs.get('scoring_version', 'N/A')})",
            f"Growth:           {_fmt(qs.get('growth'))}",
            f"Quality:          {_fmt(qs.get('quality'))}",
            f"Financial Health: {_fmt(qs.get('financial_health'))}",
            f"Valuation:        {_fmt(qs.get('valuation'))}",
            f"Momentum:         {_fmt(qs.get('momentum'))}",
            f"Data Coverage:    {qs.get('data_coverage', 0):.0%}",
        ]
    else:
        lines.append("Quant score not available.")

    lines += ["", "## Financial Metrics (TTM where applicable)"]
    if ctx.metrics:
        for name, value in ctx.metrics.items():
            lines.append(f"  {name}: {_fmt_metric(name, value)}")
    else:
        lines.append("  No financial metrics available.")

    lines += ["", "## Technical Indicators"]
    if ctx.technicals:
        for name, value in ctx.technicals.items():
            lines.append(f"  {name}: {_fmt(value)}")
    else:
        lines.append("  No technical indicators available.")

    lines += ["", "## SEC Filing Evidence (use filing_id and chunk_id for citations)"]
    if ctx.filing_chunks:
        for chunk in ctx.filing_chunks:
            lines += [
                f"--- chunk_id={chunk['id']} filing_id={chunk['filing_id']} section={chunk.get('section', 'N/A')} ---",
                chunk["text"][:800],   # keep prompt manageable
                "",
            ]
    else:
        lines.append("No filing evidence available.")

    return "\n".join(lines)


def _fmt(v) -> str:
    if v is None:
        return "N/A"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def _fmt_metric(name: str, value) -> str:
    if value is None:
        return "N/A"
    pct_metrics = {"revenue_growth", "fcf_growth", "roic", "operating_margin", "fcf_yield", "momentum50d"}
    if name in pct_metrics:
        return f"{value:.1%}"
    if name in {"pe", "debt_equity", "price_vs_sma200"}:
        return f"{value:.2f}"
    # Large dollar values
    if abs(value) >= 1_000_000_000:
        return f"${value/1e9:.2f}B"
    if abs(value) >= 1_000_000:
        return f"${value/1e6:.2f}M"
    return str(value)
