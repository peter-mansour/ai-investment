"""Research background job — runs AI analysis for a research_run row."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


async def run_research_job(ticker: str, run_id: int) -> None:
    """Called as a FastAPI BackgroundTask. Opens its own DB session."""
    from app.backend.db.session import get_session_factory
    from app.backend.db.repositories.research import ResearchRepository
    from app.backend.db.repositories.security import SecurityRepository
    from app.backend.db.repositories.price import PriceRepository
    from app.backend.db.repositories.financial_metric import FinancialMetricRepository
    from app.backend.db.repositories.quant_score import QuantScoreRepository
    from app.backend.db.repositories.filing import FilingRepository
    from app.backend.db.models.research import ResearchReport, ResearchEvidence
    from app.backend.research.prompts.builder import ResearchContext, build_user_prompt, PROMPT_VERSION
    from app.backend.research.schemas import ResearchReport as ReportSchema
    from app.backend.providers.ai.gemini import GeminiProvider
    from app.backend.research.prompts.builder import SYSTEM_PROMPT
    from app.backend.core.config import get_config
    from app.backend.quant.indicators.technical import compute_indicators

    cfg = get_config()
    factory = get_session_factory()

    async with factory() as db:
        # Mark as running
        run = await ResearchRepository(db).get_run(run_id)
        if run is None:
            logger.error("Research run %d not found", run_id)
            return

        run.status = "running"
        await db.commit()

        try:
            security = run.security if hasattr(run, "security") else None
            # Reload with company
            from sqlalchemy import select
            from sqlalchemy.orm import selectinload
            from app.backend.db.models.research import ResearchRun
            from app.backend.db.models.company import Security
            result = await db.execute(
                select(ResearchRun)
                .where(ResearchRun.id == run_id)
                .options(selectinload(ResearchRun.report))
            )
            run = result.scalar_one()

            sec_result = await db.execute(
                select(Security)
                .where(Security.id == run.security_id)
                .options(selectinload(Security.company))
            )
            security = sec_result.scalar_one()
            company = security.company

            # Gather context
            latest_price = await PriceRepository(db).get_latest(security.id)
            metrics_rows = await FinancialMetricRepository(db).get_latest_all(security.id)
            quant_score = await QuantScoreRepository(db).get_latest(security.id)
            prices_1y = await PriceRepository(db).get_year(security.id)
            closes = [p.close for p in prices_1y]
            technicals = compute_indicators(closes) if closes else {}

            # SEC filing chunks — get latest 10-K and 10-Q, top chunks
            filing_repo = FilingRepository(db)
            ten_k = await filing_repo.get_latest_by_form(company.id, "10-K")
            ten_q = await filing_repo.get_latest_by_form(company.id, "10-Q")
            filing_ids = [f.id for f in [ten_k, ten_q] if f]

            # Use FTS5 search for most relevant chunks, fallback to first N
            chunks_data: list[dict] = []
            if filing_ids:
                query_terms = f"{ticker} revenue growth risk"
                fts_chunks = await filing_repo.get_chunks_fts(query_terms, filing_ids, limit=12)
                if fts_chunks:
                    chunks_data = [
                        {"id": c.id, "filing_id": c.filing_id, "section": c.section, "text": c.text}
                        for c in fts_chunks
                    ]
                else:
                    # Fallback: first 12 chunks from the filing
                    from sqlalchemy import select as sa_select
                    from app.backend.db.models.filing import FilingChunk
                    fallback = await db.execute(
                        sa_select(FilingChunk)
                        .where(FilingChunk.filing_id.in_(filing_ids))
                        .order_by(FilingChunk.chunk_index)
                        .limit(12)
                    )
                    chunks_data = [
                        {"id": c.id, "filing_id": c.filing_id, "section": c.section, "text": c.text}
                        for c in fallback.scalars().all()
                    ]

            metrics_dict = {m.metric_name: m.metric_value for m in metrics_rows}
            quant_dict = {
                "composite": quant_score.composite_score,
                "growth": quant_score.growth_score,
                "quality": quant_score.quality_score,
                "financial_health": quant_score.financial_health_score,
                "valuation": quant_score.valuation_score,
                "momentum": quant_score.momentum_score,
                "data_coverage": quant_score.data_coverage,
                "scoring_version": quant_score.scoring_version,
            } if quant_score else None

            # Track filing metadata for confidence calculation
            has_10k_chunks = ten_k is not None
            has_10q_chunks = ten_q is not None
            most_recent_filing_date = None
            if ten_k and ten_k.filed_at:
                most_recent_filing_date = ten_k.filed_at.date() if hasattr(ten_k.filed_at, "date") else ten_k.filed_at
            elif ten_q and ten_q.filed_at:
                most_recent_filing_date = ten_q.filed_at.date() if hasattr(ten_q.filed_at, "date") else ten_q.filed_at

            ctx = ResearchContext(
                ticker=ticker,
                company_name=company.name,
                sector=company.sector,
                industry=company.industry,
                current_price=latest_price.close if latest_price else None,
                price_date=latest_price.date if latest_price else None,
                metrics=metrics_dict,
                technicals=technicals,
                quant_score=quant_dict,
                filing_chunks=chunks_data,
            )
            user_prompt = build_user_prompt(ctx)

            # Call Gemini
            if not cfg.gemini_api_key:
                raise ValueError("GEMINI_API_KEY is not set")

            ai = GeminiProvider(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
            ai_result = await ai.generate_structured(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
                response_model=ReportSchema,
                temperature=0.2,
                max_output_tokens=8192,
            )

            report_data: ReportSchema | None = ai_result.parsed_output
            structured_json = report_data.model_dump_json() if report_data else None

            # Calculate deterministic confidence (spec §24a)
            from app.backend.research.confidence import ConfidenceInput, calculate_confidence
            evidence_items = [e.__dict__ for e in report_data.evidence] if report_data and report_data.evidence else []
            conf_input = ConfidenceInput(
                bull_case=report_data.bull_case if report_data else [],
                bear_case=report_data.bear_case if report_data else [],
                risks=report_data.risks if report_data else [],
                catalysts=report_data.catalysts if report_data else [],
                evidence_items=evidence_items,
                has_10k_chunks=has_10k_chunks,
                has_10q_chunks=has_10q_chunks,
                total_filing_chunks=len(chunks_data),
                num_metrics=sum(1 for v in metrics_dict.values() if v is not None),
                most_recent_filing_date=most_recent_filing_date,
                quant_composite=quant_dict.get("composite") if quant_dict else None,
            )
            conf_result = calculate_confidence(conf_input)
            logger.info(
                "[%s] Research confidence: %.4f (eq=%.1f ec=%.1f sq=%.1f df=%.1f ac=%.1f)",
                ticker,
                conf_result.research_confidence,
                conf_result.evidence_quality,
                conf_result.evidence_coverage,
                conf_result.source_quality,
                conf_result.data_freshness,
                conf_result.analysis_consistency,
            )

            # Save report
            report = ResearchReport(
                research_run_id=run_id,
                ticker=ticker,
                price_at_time=latest_price.close if latest_price else None,
                quant_score=quant_dict.get("composite") if quant_dict else None,
                structured_output=structured_json,
                raw_output=ai_result.raw_output,
                research_confidence=conf_result.research_confidence,
                conf_evidence_quality=conf_result.evidence_quality,
                conf_evidence_coverage=conf_result.evidence_coverage,
                conf_source_quality=conf_result.source_quality,
                conf_data_freshness=conf_result.data_freshness,
                conf_analysis_consistency=conf_result.analysis_consistency,
            )
            db.add(report)

            # Save evidence
            if report_data and report_data.evidence:
                for ev in report_data.evidence:
                    db.add(ResearchEvidence(
                        research_run_id=run_id,
                        filing_id=ev.filing_id,
                        chunk_id=ev.chunk_id,
                        claim=ev.claim,
                    ))

            run.status = "completed"
            run.completed_at = datetime.now(timezone.utc)
            run.provider = "gemini"
            run.model = cfg.gemini_model
            run.prompt_version = PROMPT_VERSION
            await db.commit()
            logger.info("[%s] Research run %d completed.", ticker, run_id)

        except Exception as exc:
            logger.error("[%s] Research run %d failed: %s", ticker, run_id, exc, exc_info=True)
            try:
                run.status = "failed"
                run.error_message = str(exc)
                await db.commit()
            except Exception:
                pass
