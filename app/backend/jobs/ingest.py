"""Ticker ingestion job — orchestrates Yahoo + SEC data pipeline for one ticker.

Called on first lookup or manual refresh.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def ingest_ticker(ticker: str, db: AsyncSession) -> None:
    """Full ingestion pipeline: Yahoo prices + SEC facts + metrics + quant score."""
    from app.backend.core.config import get_config
    from app.backend.providers.market.yahoo import YahooFinanceProvider
    from app.backend.providers.sec.edgar import SECDataProvider
    from app.backend.db.repositories.company import CompanyRepository
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.price import PriceRepository
    from app.backend.db.repositories.financial_fact import FinancialFactRepository
    from app.backend.db.repositories.filing import FilingRepository
    from app.backend.db.models.company import Company, Security
    from app.backend.db.models.price import DailyPrice
    from app.backend.db.models.financial_fact import FinancialFact
    from app.backend.db.models.filing import Filing

    cfg = get_config()
    yahoo = YahooFinanceProvider()
    sec = SECDataProvider(cfg.sec_user_agent)

    try:
        # ── 1. Yahoo: company info + prices ──────────────────────────────
        logger.info("[%s] Fetching Yahoo Finance data …", ticker)
        info = await yahoo.get_security_info(ticker)

        company_repo = CompanyRepository(db)
        security_repo = SecurityRepository(db)

        company = await company_repo.upsert(
            cik=None,
            name=info.name,
            sector=info.sector,
            industry=info.industry,
            description=info.description,
            updated_at=datetime.now(timezone.utc),
        )

        security = await security_repo.get_or_create(ticker, company)
        if info.exchange:
            security.exchange = info.exchange
        if info.currency:
            security.currency = info.currency
        await db.flush()

        end_date = date.today()
        start_date = end_date - timedelta(days=400)
        logger.info("[%s] Fetching 1 year of prices …", ticker)
        bars = await yahoo.get_daily_prices(ticker, start_date, end_date)

        price_rows = [
            DailyPrice(
                security_id=security.id,
                date=b.date,
                open=b.open,
                high=b.high,
                low=b.low,
                close=b.close,
                adjusted_close=b.adjusted_close,
                volume=b.volume,
            )
            for b in bars
        ]
        await PriceRepository(db).upsert_batch(price_rows)
        await db.commit()
        logger.info("[%s] Saved %d price bars.", ticker, len(price_rows))

        # ── 2. SEC: CIK lookup ────────────────────────────────────────────
        logger.info("[%s] Looking up CIK via SEC …", ticker)
        cik = await sec.get_cik_from_tickers_json(ticker)
        if not cik:
            logger.warning("[%s] CIK not found — skipping SEC ingestion", ticker)
            await _compute_metrics_and_score(ticker, security.id, company.id, db)
            return

        company.cik = cik
        await db.flush()

        # ── 3. SEC: filings metadata ──────────────────────────────────────
        logger.info("[%s] Fetching SEC submissions (CIK=%s) …", ticker, cik)
        sec_company = await sec.get_company(cik)
        company.name = sec_company.name or company.name

        filing_repo = FilingRepository(db)
        for sec_filing in sec_company.filings:
            existing = await filing_repo.get_by_accession(company.id, sec_filing.accession_number)
            if existing:
                continue
            filing = Filing(
                company_id=company.id,
                accession_number=sec_filing.accession_number,
                form=sec_filing.form,
                filing_date=sec_filing.filing_date,
                period_end=sec_filing.period_end,
                primary_document=sec_filing.primary_document,
                filing_url=sec_filing.filing_url,
            )
            db.add(filing)
        await db.commit()
        logger.info("[%s] Saved %d filings.", ticker, len(sec_company.filings))

        # ── 4. SEC: XBRL facts ────────────────────────────────────────────
        logger.info("[%s] Fetching XBRL company facts …", ticker)
        facts_json = await sec.get_company_facts(cik)
        from app.backend.financials.normalization.xbrl import normalize_facts
        fact_dicts = normalize_facts(facts_json, company.id)

        fact_rows = [
            FinancialFact(
                company_id=d["company_id"],
                taxonomy=d["taxonomy"],
                concept=d["concept"],
                unit=d["unit"],
                value=d["value"],
                period_start=d["period_start"],
                period_end=d["period_end"],
                instant_date=d["instant_date"],
                filed_at=d["filed_at"],
                available_at=d["available_at"],
                form=d["form"],
                accession_number=d["accession_number"],
                frame=d["frame"],
            )
            for d in fact_dicts
        ]
        await FinancialFactRepository(db).upsert_batch(fact_rows)
        await db.commit()
        logger.info("[%s] Saved %d financial facts.", ticker, len(fact_rows))

        # ── 5. Filing extraction (10-K, 10-Q) ────────────────────────────
        await _extract_filings(ticker, company.id, cik, db, sec)

        # ── 6. Metrics + quant score ──────────────────────────────────────
        await _compute_metrics_and_score(ticker, security.id, company.id, db)

    finally:
        await sec.close()


async def _extract_filings(
    ticker: str,
    company_id: int,
    cik: str,
    db: AsyncSession,
    sec,
) -> None:
    from app.backend.db.repositories.filing import FilingRepository
    from app.backend.db.models.filing import FilingChunk
    from app.backend.research.retrieval.extractor import extract_chunks

    filing_repo = FilingRepository(db)
    for form in ("10-K", "10-Q"):
        filing = await filing_repo.get_latest_by_form(company_id, form)
        if not filing or not filing.primary_document:
            continue
        # Skip if already chunked
        existing = await filing_repo.get_latest_by_form(company_id, form)
        if existing and existing.content_hash:
            logger.debug("[%s] %s already extracted, skipping", ticker, form)
            continue
        try:
            logger.info("[%s] Downloading %s filing …", ticker, form)
            html_bytes = await sec.download_filing(cik, filing.accession_number, filing.primary_document)
            chunks = extract_chunks(html_bytes, form)
            for c in chunks:
                db.add(FilingChunk(
                    filing_id=filing.id,
                    chunk_index=c.chunk_index,
                    section=c.section,
                    subsection=c.subsection,
                    text=c.text,
                    token_count=c.token_count,
                    content_hash=c.content_hash,
                ))
            filing.content_hash = f"extracted_{len(chunks)}"
            await db.commit()
            logger.info("[%s] Saved %d chunks for %s", ticker, len(chunks), form)
        except Exception as exc:
            logger.warning("[%s] Filing extraction failed for %s: %s", ticker, form, exc)
            await db.rollback()


async def _compute_metrics_and_score(
    ticker: str,
    security_id: int,
    company_id: int,
    db: AsyncSession,
) -> None:
    from datetime import date as date_cls
    from app.backend.db.repositories.price import PriceRepository
    from app.backend.db.repositories.financial_fact import FinancialFactRepository
    from app.backend.db.repositories.financial_metric import FinancialMetricRepository
    from app.backend.db.repositories.quant_score import QuantScoreRepository
    from app.backend.db.models.financial_metric import FinancialMetric
    from app.backend.db.models.quant_score import QuantScore
    from app.backend.financials.metrics.calculators import (
        FactRow, calc_revenue, calc_revenue_growth, calc_net_income, calc_eps,
        calc_operating_cash_flow, calc_capex, calc_fcf, calc_fcf_growth,
        calc_roic, calc_operating_margin, calc_debt_equity, calc_pe, calc_fcf_yield,
        latest_balance,
    )
    from app.backend.quant.indicators.technical import compute_indicators
    from app.backend.quant.scoring.heuristic import calculate_quant_score, QuantInput

    logger.info("[%s] Computing metrics and quant score …", ticker)
    today = date_cls.today()

    fact_repo = FinancialFactRepository(db)
    metric_repo = FinancialMetricRepository(db)
    price_repo = PriceRepository(db)

    def get_rows(concept_suffix: str) -> list[FactRow]:
        """Fetch facts for a canonical concept suffix (e.g. 'revenue')."""
        import asyncio
        # Synchronous call inside async context — use cached data
        return _fact_cache.get(concept_suffix, [])

    # Build fact cache
    all_facts = await _load_fact_cache(company_id, db)
    _fact_cache = all_facts

    def rows(key: str) -> list[FactRow]:
        return _fact_cache.get(key, [])

    # Calculate metrics
    revenue = calc_revenue(rows("revenue"))
    revenue_growth = calc_revenue_growth(rows("revenue"))
    net_income = calc_net_income(rows("net_income"))
    eps = calc_eps(rows("eps_diluted")) or calc_eps(rows("eps_basic"))
    ocf = calc_operating_cash_flow(rows("operating_cash_flow"))
    capex = calc_capex(rows("capex"))
    fcf = calc_fcf(ocf, capex)
    fcf_growth = calc_fcf_growth(rows("operating_cash_flow"), rows("capex"))
    roic = calc_roic(rows("operating_income"), rows("total_assets"), rows("total_liabilities"))
    op_margin = calc_operating_margin(rows("operating_income"), rows("revenue"))
    debt_equity = calc_debt_equity(rows("long_term_debt"), rows("equity"))
    cash = latest_balance(rows("cash"))

    # Market price for P/E and FCF yield
    latest_price_row = await price_repo.get_latest(security_id)
    price = latest_price_row.close if latest_price_row else None

    # Market cap approximation: not available from SEC — skip for MVP P/E uses EPS
    pe = calc_pe(price, eps)
    # FCF yield needs market cap — approximate from price * shares outstanding (not stored)
    # Leave as None if we can't compute it properly
    fcf_yield = None

    metrics = {
        "revenue": revenue,
        "revenue_growth": revenue_growth,
        "net_income": net_income,
        "eps": eps,
        "operating_cash_flow": ocf,
        "capex": capex,
        "fcf": fcf,
        "fcf_growth": fcf_growth,
        "roic": roic,
        "operating_margin": op_margin,
        "debt_equity": debt_equity,
        "cash": cash,
        "pe": pe,
        "fcf_yield": fcf_yield,
    }

    for name, value in metrics.items():
        m = FinancialMetric(
            security_id=security_id,
            as_of_date=today,
            metric_name=name,
            metric_value=value,
            calculation_version="mvp_v1",
        )
        await metric_repo.upsert(m)

    # Technical indicators
    prices_1y = await price_repo.get_year(security_id)
    closes = [p.close for p in prices_1y]
    technicals = compute_indicators(closes) if closes else {}

    # Quant score
    quant_input = QuantInput(
        revenue_growth=revenue_growth,
        fcf_growth=fcf_growth,
        roic=roic,
        operating_margin=op_margin,
        debt_equity=debt_equity,
        pe=pe,
        fcf_yield=fcf_yield,
        momentum50d=technicals.get("momentum50d"),
        price_vs_sma200=technicals.get("price_vs_sma200"),
    )
    result = calculate_quant_score(quant_input)

    score = QuantScore(
        security_id=security_id,
        as_of_date=today,
        growth_score=result.growth_score,
        quality_score=result.quality_score,
        financial_health_score=result.financial_health_score,
        valuation_score=result.valuation_score,
        momentum_score=result.momentum_score,
        composite_score=result.composite_score,
        data_coverage=result.data_coverage,
        scoring_version=result.scoring_version,
    )
    await QuantScoreRepository(db).upsert(score)
    await db.commit()
    logger.info("[%s] Metrics and quant score saved.", ticker)


async def _load_fact_cache(company_id: int, db: AsyncSession) -> dict[str, list]:
    """Load all financial facts into a dict keyed by canonical concept."""
    from sqlalchemy import select
    from app.backend.db.models.financial_fact import FinancialFact
    from app.backend.financials.metrics.calculators import FactRow

    result = await db.execute(
        select(FinancialFact).where(FinancialFact.company_id == company_id)
    )
    facts = result.scalars().all()

    cache: dict[str, list[FactRow]] = {}
    for f in facts:
        # concept stored as "XBRLTag|canonical_name"
        canonical = f.concept.split("|")[-1] if "|" in f.concept else f.concept
        if f.period_end is None:
            continue
        row = FactRow(
            period_end=f.period_end,
            period_start=f.period_start,
            value=f.value,
            form=f.form or "",
        )
        cache.setdefault(canonical, []).append(row)

    return cache
