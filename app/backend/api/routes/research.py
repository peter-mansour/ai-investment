"""Research polling route — GET /research/{id}."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.backend.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["research"])


@router.get("/research/{run_id}")
async def get_research(run_id: int, db: AsyncSession = Depends(get_db)):
    """Poll a research run by ID."""
    from app.backend.db.repositories.research import ResearchRepository

    run = await ResearchRepository(db).get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Research run {run_id} not found")

    report = run.report
    evidence = run.evidence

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
            "research_confidence": report.research_confidence,
            "conf_evidence_quality": report.conf_evidence_quality,
            "conf_evidence_coverage": report.conf_evidence_coverage,
            "conf_source_quality": report.conf_source_quality,
            "conf_data_freshness": report.conf_data_freshness,
            "conf_analysis_consistency": report.conf_analysis_consistency,
        } if report else None,
        "evidence": [
            {
                "id": e.id,
                "filing_id": e.filing_id,
                "chunk_id": e.chunk_id,
                "claim": e.claim,
            }
            for e in (evidence or [])
        ],
    }
