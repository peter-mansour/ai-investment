"""Financial metrics calculator — pure deterministic functions, no DB/network calls.

All inputs are lists of (period_end: date, value: float) tuples.
All outputs are float | None. Missing data stays NULL, never zero.
"""
from __future__ import annotations

from datetime import date
from typing import NamedTuple


class FactRow(NamedTuple):
    period_end: date
    period_start: date | None
    value: float
    form: str


# ── TTM helpers ──────────────────────────────────────────────────────────────

def ttm_sum(rows: list[FactRow]) -> float | None:
    """Sum the latest 4 non-overlapping quarterly periods (TTM for flow items)."""
    quarters = _latest_quarters(rows, n=4)
    if len(quarters) < 4:
        return None
    return sum(q.value for q in quarters)


def latest_balance(rows: list[FactRow]) -> float | None:
    """Return the most recent value (for balance-sheet point-in-time items)."""
    items = [r for r in rows if r.value is not None]
    if not items:
        return None
    return max(items, key=lambda r: r.period_end).value


def _latest_quarters(rows: list[FactRow], n: int) -> list[FactRow]:
    """Return the n most-recent non-overlapping quarterly rows."""
    quarterly = [r for r in rows if r.form in ("10-Q", "10-Q/A") or _is_quarter(r)]
    quarterly.sort(key=lambda r: r.period_end, reverse=True)
    selected: list[FactRow] = []
    used_ends: set[date] = set()
    for row in quarterly:
        if row.period_end not in used_ends:
            selected.append(row)
            used_ends.add(row.period_end)
        if len(selected) == n:
            break
    return selected


def _is_quarter(row: FactRow) -> bool:
    if row.period_start is None:
        return False
    delta = (row.period_end - row.period_start).days
    return 60 <= delta <= 105  # roughly one quarter


# ── Individual metric calculators ────────────────────────────────────────────

def calc_revenue(revenue_rows: list[FactRow]) -> float | None:
    return ttm_sum(revenue_rows)


def calc_revenue_growth(revenue_rows: list[FactRow]) -> float | None:
    """YoY TTM revenue growth."""
    curr = ttm_sum(revenue_rows)
    if curr is None:
        return None
    # Prior TTM: same calculation but offset by 4 quarters
    quarters = _latest_quarters(revenue_rows, n=8)
    if len(quarters) < 8:
        return None
    prior_quarters = quarters[4:]
    prior = sum(q.value for q in prior_quarters)
    if prior == 0:
        return None
    return (curr - prior) / abs(prior)


def calc_net_income(net_income_rows: list[FactRow]) -> float | None:
    return ttm_sum(net_income_rows)


def calc_eps(eps_rows: list[FactRow]) -> float | None:
    """Use latest annual or TTM diluted EPS."""
    annual = [r for r in eps_rows if r.form in ("10-K", "10-K/A")]
    if annual:
        return max(annual, key=lambda r: r.period_end).value
    return ttm_sum(eps_rows)


def calc_operating_cash_flow(ocf_rows: list[FactRow]) -> float | None:
    return ttm_sum(ocf_rows)


def calc_capex(capex_rows: list[FactRow]) -> float | None:
    v = ttm_sum(capex_rows)
    if v is None:
        return None
    # CapEx is usually reported as a positive outflow in SEC data
    return abs(v)


def calc_fcf(ocf: float | None, capex: float | None) -> float | None:
    if ocf is None or capex is None:
        return None
    return ocf - capex


def calc_fcf_growth(ocf_rows: list[FactRow], capex_rows: list[FactRow]) -> float | None:
    """YoY TTM FCF growth."""
    def fcf_for_quarters(ocf_qs: list[FactRow], capex_qs: list[FactRow]) -> float | None:
        ocf = sum(q.value for q in ocf_qs) if ocf_qs else None
        capex = abs(sum(q.value for q in capex_qs)) if capex_qs else None
        return calc_fcf(ocf, capex)

    curr_ocf = _latest_quarters(ocf_rows, 4)
    curr_capex = _latest_quarters(capex_rows, 4)
    prior_ocf = _latest_quarters(ocf_rows, 8)[4:]
    prior_capex = _latest_quarters(capex_rows, 8)[4:]

    if len(curr_ocf) < 4 or len(curr_capex) < 4:
        return None
    if len(prior_ocf) < 4 or len(prior_capex) < 4:
        return None

    curr = fcf_for_quarters(curr_ocf, curr_capex)
    prior = fcf_for_quarters(prior_ocf, prior_capex)
    if curr is None or prior is None or prior == 0:
        return None
    return (curr - prior) / abs(prior)


def calc_roic(
    operating_income_rows: list[FactRow],
    total_assets_rows: list[FactRow],
    total_liabilities_rows: list[FactRow],
    tax_rate: float = 0.21,
) -> float | None:
    """ROIC = NOPAT / Invested Capital.
    NOPAT = Operating Income * (1 - tax_rate) TTM
    Invested Capital = Total Assets - Total Liabilities (latest balance)
    """
    nopat_base = ttm_sum(operating_income_rows)
    assets = latest_balance(total_assets_rows)
    liabilities = latest_balance(total_liabilities_rows)
    if nopat_base is None or assets is None or liabilities is None:
        return None
    nopat = nopat_base * (1 - tax_rate)
    invested_capital = assets - liabilities
    if invested_capital <= 0:
        return None
    return nopat / invested_capital


def calc_operating_margin(
    operating_income_rows: list[FactRow],
    revenue_rows: list[FactRow],
) -> float | None:
    op_income = ttm_sum(operating_income_rows)
    revenue = ttm_sum(revenue_rows)
    if op_income is None or revenue is None or revenue == 0:
        return None
    return op_income / revenue


def calc_debt_equity(
    long_term_debt_rows: list[FactRow],
    equity_rows: list[FactRow],
) -> float | None:
    debt = latest_balance(long_term_debt_rows)
    equity = latest_balance(equity_rows)
    if debt is None or equity is None or equity == 0:
        return None
    return debt / equity


def calc_pe(price: float | None, eps: float | None) -> float | None:
    """P/E from current price and TTM EPS. NULL if earnings negative."""
    if price is None or eps is None or eps <= 0:
        return None
    return price / eps


def calc_fcf_yield(fcf: float | None, market_cap: float | None) -> float | None:
    """FCF Yield = FCF / Market Cap."""
    if fcf is None or market_cap is None or market_cap <= 0:
        return None
    return fcf / market_cap
