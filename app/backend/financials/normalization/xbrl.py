"""XBRL normalizer — maps SEC us-gaap tags to canonical concept names.

Priority-ordered tag lists per concept. First non-null value wins.
Unknown tags are logged and skipped — ingestion is never blocked.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

# ── Tag priority maps ────────────────────────────────────────────────────────
# Each entry is (canonical_name, [tag1, tag2, ...]) in priority order.

CONCEPT_TAG_MAP: dict[str, list[str]] = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "SalesRevenueGoodsNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ],
    "net_income": [
        "NetIncomeLoss",
        "NetIncomeLossAvailableToCommonStockholdersBasic",
        "ProfitLoss",
    ],
    "eps_basic": [
        "EarningsPerShareBasic",
    ],
    "eps_diluted": [
        "EarningsPerShareDiluted",
    ],
    "total_assets": [
        "Assets",
    ],
    "total_liabilities": [
        "Liabilities",
        "LiabilitiesAndStockholdersEquity",
    ],
    "equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "cash": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsAndShortTermInvestments",
        "Cash",
    ],
    "operating_cash_flow": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "CapitalExpendituresIncurredButNotYetPaid",
        "PaymentsForCapitalImprovements",
    ],
    "operating_income": [
        "OperatingIncomeLoss",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    ],
    "long_term_debt": [
        "LongTermDebt",
        "LongTermDebtNoncurrent",
        "DebtAndCapitalLeaseObligations",
    ],
}


def normalize_facts(company_facts_json: dict, company_id: int) -> list[dict]:
    """
    Extract normalized financial facts from SEC companyfacts JSON.

    Returns a list of dicts ready to insert into financial_facts.
    Each dict has: company_id, taxonomy, concept, unit, value,
                   period_start, period_end, instant_date,
                   filed_at, available_at, form, accession_number, frame.
    """
    rows: list[dict] = []
    us_gaap = company_facts_json.get("facts", {}).get("us-gaap", {})

    for canonical, tags in CONCEPT_TAG_MAP.items():
        for tag in tags:
            tag_data = us_gaap.get(tag)
            if not tag_data:
                continue
            units = tag_data.get("units", {})
            # Revenue/income in USD, EPS in USD/shares
            for unit_key, entries in units.items():
                for entry in entries:
                    form = entry.get("form", "")
                    if form not in ("10-K", "10-Q", "10-K/A", "10-Q/A"):
                        continue
                    val = entry.get("val")
                    if val is None:
                        continue
                    period_start = _parse_date(entry.get("start"))
                    period_end = _parse_date(entry.get("end"))
                    filed_str = entry.get("filed")
                    filed_at = _parse_date(filed_str)
                    available_at = (
                        datetime(filed_at.year, filed_at.month, filed_at.day, tzinfo=timezone.utc)
                        if filed_at else None
                    )
                    rows.append({
                        "company_id": company_id,
                        "taxonomy": "us-gaap",
                        "concept": f"{tag}|{canonical}",   # store both for traceability
                        "unit": unit_key,
                        "value": float(val),
                        "period_start": period_start,
                        "period_end": period_end,
                        "instant_date": period_end if not period_start else None,
                        "filed_at": filed_at,
                        "available_at": available_at,
                        "form": form,
                        "accession_number": entry.get("accn"),
                        "frame": entry.get("frame"),
                    })
            break  # found a tag with data — don't try lower-priority tags

    logger.debug("Normalized %d facts for company_id=%d", len(rows), company_id)
    return rows


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None
