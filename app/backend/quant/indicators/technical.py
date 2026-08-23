"""Technical indicators — pure functions over a list of closing prices.

All inputs: list[float] ordered oldest → newest.
All outputs: float | None. Never raises on insufficient data.
"""
from __future__ import annotations

import math
from typing import Any


def _safe(v: Any) -> float | None:
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def sma(closes: list[float], period: int) -> float | None:
    if len(closes) < period:
        return None
    window = closes[-period:]
    return sum(window) / period


def rsi(closes: list[float], period: int = 14) -> float | None:
    """Wilder RSI."""
    if len(closes) < period + 1:
        return None
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(d, 0.0) for d in deltas]
    losses = [abs(min(d, 0.0)) for d in deltas]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1 + rs))


def momentum(closes: list[float], period: int = 50) -> float | None:
    """price / price_n_days_ago - 1"""
    if len(closes) <= period:
        return None
    past = closes[-(period + 1)]
    current = closes[-1]
    if past == 0:
        return None
    return (current / past) - 1.0


def max_drawdown(closes: list[float]) -> float | None:
    """Maximum drawdown over the supplied price series (negative number)."""
    if len(closes) < 2:
        return None
    peak = closes[0]
    max_dd = 0.0
    for price in closes:
        if price > peak:
            peak = price
        if peak > 0:
            dd = (price - peak) / peak
            if dd < max_dd:
                max_dd = dd
    return max_dd


def compute_indicators(closes: list[float]) -> dict[str, float | None]:
    """Compute all MVP technical indicators from a 1-year close series."""
    current = closes[-1] if closes else None
    sma200 = sma(closes, 200)
    price_vs_sma200: float | None = None
    if current is not None and sma200 is not None and sma200 > 0:
        price_vs_sma200 = (current / sma200) - 1.0

    return {
        "sma20": sma(closes, 20),
        "sma50": sma(closes, 50),
        "sma200": sma200,
        "rsi14": rsi(closes, 14),
        "momentum50d": momentum(closes, 50),
        "max_drawdown_1y": max_drawdown(closes),
        "price_vs_sma200": price_vs_sma200,
        "current_price": _safe(current),
    }
