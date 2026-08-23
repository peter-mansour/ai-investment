"""Stocks API routes — GET /stocks, GET /stocks/{ticker}, prices, metrics, technicals, quant, filings."""
from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.backend.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["stocks"])


@router.get("/stocks")
async def list_stocks(db: AsyncSession = Depends(get_db)):
    """Return all tracked securities."""
    from app.backend.db.repositories.security import SecurityRepository
    repo = SecurityRepository(db)
    securities = await repo.list_all()
    return [{"ticker": s.ticker, "name": s.company.name if s.company else None} for s in securities]


@router.get("/stocks/{ticker}")
async def get_stock(ticker: str, db: AsyncSession = Depends(get_db)):
    """Return company + latest price + latest quant score for a ticker.
    Triggers ingestion if the ticker has never been seen before.
    """
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.jobs.ingest import ingest_ticker

    repo = SecurityRepository(db)
    security = await repo.get_by_ticker(ticker.upper())

    if security is None:
        # First time — ingest synchronously so the caller gets data immediately
        logger.info("Ticker %s not found — triggering ingestion", ticker.upper())
        try:
            await ingest_ticker(ticker.upper(), db)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Ingestion failed: {exc}") from exc
        security = await repo.get_by_ticker(ticker.upper())
        if security is None:
            raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    from app.backend.db.repositories.price import PriceRepository
    from app.backend.db.repositories.quant_score import QuantScoreRepository

    latest_price = await PriceRepository(db).get_latest(security.id)
    latest_score = await QuantScoreRepository(db).get_latest(security.id)

    return {
        "ticker": security.ticker,
        "name": security.company.name if security.company else None,
        "sector": security.company.sector if security.company else None,
        "industry": security.company.industry if security.company else None,
        "description": security.company.description if security.company else None,
        "exchange": security.exchange,
        "currency": security.currency,
        "latest_price": latest_price.close if latest_price else None,
        "price_date": latest_price.date.isoformat() if latest_price else None,
        "quant_score": {
            "composite": latest_score.composite_score,
            "growth": latest_score.growth_score,
            "quality": latest_score.quality_score,
            "financial_health": latest_score.financial_health_score,
            "valuation": latest_score.valuation_score,
            "momentum": latest_score.momentum_score,
            "data_coverage": latest_score.data_coverage,
            "scoring_version": latest_score.scoring_version,
            "as_of_date": latest_score.as_of_date.isoformat(),
        } if latest_score else None,
    }


@router.get("/stocks/{ticker}/prices")
async def get_prices(ticker: str, db: AsyncSession = Depends(get_db)):
    """Return 1 year of daily OHLCV for the price chart."""
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.price import PriceRepository

    security = await SecurityRepository(db).get_by_ticker(ticker.upper())
    if security is None:
        raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    prices = await PriceRepository(db).get_year(security.id)
    return [
        {
            "date": p.date.isoformat(),
            "open": p.open,
            "high": p.high,
            "low": p.low,
            "close": p.close,
            "adjusted_close": p.adjusted_close,
            "volume": p.volume,
        }
        for p in prices
    ]


@router.get("/stocks/{ticker}/metrics")
async def get_metrics(ticker: str, db: AsyncSession = Depends(get_db)):
    """Return latest financial metrics."""
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.financial_metric import FinancialMetricRepository

    security = await SecurityRepository(db).get_by_ticker(ticker.upper())
    if security is None:
        raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    metrics = await FinancialMetricRepository(db).get_latest_all(security.id)
    return {m.metric_name: m.metric_value for m in metrics}


@router.get("/stocks/{ticker}/technicals")
async def get_technicals(ticker: str, db: AsyncSession = Depends(get_db)):
    """Return latest technical indicators calculated from price history."""
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.price import PriceRepository
    from app.backend.quant.indicators.technical import compute_indicators

    security = await SecurityRepository(db).get_by_ticker(ticker.upper())
    if security is None:
        raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    prices = await PriceRepository(db).get_year(security.id)
    if not prices:
        return {}

    closes = [p.close for p in prices]
    return compute_indicators(closes)


@router.get("/stocks/{ticker}/quant")
async def get_quant(ticker: str, db: AsyncSession = Depends(get_db)):
    """Return latest quant score with full factor breakdown."""
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.quant_score import QuantScoreRepository

    security = await SecurityRepository(db).get_by_ticker(ticker.upper())
    if security is None:
        raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    score = await QuantScoreRepository(db).get_latest(security.id)
    if score is None:
        raise HTTPException(status_code=404, detail="No quant score available")

    return {
        "composite": score.composite_score,
        "growth": score.growth_score,
        "quality": score.quality_score,
        "financial_health": score.financial_health_score,
        "valuation": score.valuation_score,
        "momentum": score.momentum_score,
        "data_coverage": score.data_coverage,
        "scoring_version": score.scoring_version,
        "as_of_date": score.as_of_date.isoformat(),
    }


@router.get("/stocks/{ticker}/filings")
async def get_filings(ticker: str, db: AsyncSession = Depends(get_db)):
    """Return list of filings (10-K and 10-Q) for the ticker."""
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.filing import FilingRepository

    security = await SecurityRepository(db).get_by_ticker(ticker.upper())
    if security is None:
        raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    filings = await FilingRepository(db).get_by_company(security.company_id)
    return [
        {
            "id": f.id,
            "form": f.form,
            "filing_date": f.filing_date.isoformat() if f.filing_date else None,
            "period_end": f.period_end.isoformat() if f.period_end else None,
            "filing_url": f.filing_url,
        }
        for f in filings
    ]


@router.get("/stocks/{ticker}/research")
async def get_research_for_ticker(ticker: str, db: AsyncSession = Depends(get_db)):
    """Return the latest completed research report for a ticker."""
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.research import ResearchRepository

    security = await SecurityRepository(db).get_by_ticker(ticker.upper())
    if security is None:
        raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    run = await ResearchRepository(db).get_latest_completed(security.id)
    if run is None:
        return None

    return _format_run(run)


@router.post("/stocks/{ticker}/research", status_code=202)
async def create_research(
    ticker: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Queue a new AI research run. Returns run_id immediately; poll GET /research/{id}."""
    from datetime import datetime, timezone
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.research import ResearchRepository
    from app.backend.jobs.research import run_research_job
    from app.backend.db.models.research import ResearchRun

    security = await SecurityRepository(db).get_by_ticker(ticker.upper())
    if security is None:
        raise HTTPException(status_code=404, detail=f"Ticker {ticker.upper()} not found")

    run = ResearchRun(
        security_id=security.id,
        requested_at=datetime.now(timezone.utc),
        status="queued",
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    run_id = run.id
    background_tasks.add_task(run_research_job, ticker.upper(), run_id)

    return {"research_run_id": run_id, "status": "queued"}


def _format_run(run) -> dict:
    report = run.report
    return {
        "run_id": run.id,
        "status": run.status,
        "provider": run.provider,
        "model": run.model,
        "requested_at": run.requested_at.isoformat() if run.requested_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "error_message": run.error_message,
        "report": {
            "ticker": report.ticker,
            "price_at_time": report.price_at_time,
            "quant_score": report.quant_score,
            "structured_output": report.structured_output,
        } if report else None,
    }
