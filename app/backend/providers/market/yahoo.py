"""Yahoo Finance provider — wraps yfinance behind the MarketDataProvider protocol."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Protocol

logger = logging.getLogger(__name__)


# ── Value objects ────────────────────────────────────────────────────────────

@dataclass
class SecurityInfo:
    ticker: str
    name: str
    exchange: str | None
    currency: str | None
    sector: str | None
    industry: str | None
    description: str | None
    cik: str | None  # not available from Yahoo — filled in by SEC later


@dataclass
class PriceBar:
    date: date
    open: float | None
    high: float | None
    low: float | None
    close: float
    adjusted_close: float | None
    volume: int | None


# ── Protocol ─────────────────────────────────────────────────────────────────

class MarketDataProvider(Protocol):
    async def get_security_info(self, ticker: str) -> SecurityInfo: ...
    async def get_daily_prices(self, ticker: str, start: date, end: date) -> list[PriceBar]: ...


# ── Yahoo Finance implementation ──────────────────────────────────────────────

class YahooFinanceProvider:
    """Wraps yfinance. Import of yfinance is deferred to methods so the module
    can be imported without yfinance installed (useful in test stubs)."""

    async def get_security_info(self, ticker: str) -> SecurityInfo:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, self._sync_get_info, ticker
        )

    def _sync_get_info(self, ticker: str) -> SecurityInfo:
        import yfinance as yf
        t = yf.Ticker(ticker)
        info = t.info or {}
        return SecurityInfo(
            ticker=ticker.upper(),
            name=info.get("longName") or info.get("shortName") or ticker,
            exchange=info.get("exchange"),
            currency=info.get("currency"),
            sector=info.get("sector"),
            industry=info.get("industry"),
            description=info.get("longBusinessSummary"),
            cik=None,
        )

    async def get_daily_prices(self, ticker: str, start: date, end: date) -> list[PriceBar]:
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, self._sync_get_prices, ticker, start, end
        )

    def _sync_get_prices(self, ticker: str, start: date, end: date) -> list[PriceBar]:
        import yfinance as yf
        import pandas as pd
        df = yf.Ticker(ticker).history(start=start.isoformat(), end=end.isoformat(), auto_adjust=False)
        if df is None or df.empty:
            logger.warning("No price data returned for %s", ticker)
            return []
        bars: list[PriceBar] = []
        for ts, row in df.iterrows():
            d = ts.date() if hasattr(ts, "date") else ts
            bars.append(PriceBar(
                date=d,
                open=_safe_float(row.get("Open")),
                high=_safe_float(row.get("High")),
                low=_safe_float(row.get("Low")),
                close=float(row["Close"]),
                adjusted_close=_safe_float(row.get("Adj Close")),
                volume=_safe_int(row.get("Volume")),
            ))
        return bars


def _safe_float(v) -> float | None:
    try:
        f = float(v)
        import math
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def _safe_int(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None
