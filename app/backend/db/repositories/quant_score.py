"""Quant score repository."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backend.db.models.quant_score import QuantScore


class QuantScoreRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_latest(self, security_id: int) -> QuantScore | None:
        result = await self._db.execute(
            select(QuantScore)
            .where(QuantScore.security_id == security_id)
            .order_by(QuantScore.as_of_date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def upsert(self, score: QuantScore) -> None:
        from sqlalchemy.dialects.sqlite import insert
        stmt = (
            insert(QuantScore)
            .values(
                security_id=score.security_id,
                as_of_date=score.as_of_date,
                growth_score=score.growth_score,
                quality_score=score.quality_score,
                financial_health_score=score.financial_health_score,
                valuation_score=score.valuation_score,
                momentum_score=score.momentum_score,
                composite_score=score.composite_score,
                data_coverage=score.data_coverage,
                scoring_version=score.scoring_version,
            )
            .on_conflict_do_update(
                index_elements=["security_id", "as_of_date"],
                set_={
                    "growth_score": score.growth_score,
                    "quality_score": score.quality_score,
                    "financial_health_score": score.financial_health_score,
                    "valuation_score": score.valuation_score,
                    "momentum_score": score.momentum_score,
                    "composite_score": score.composite_score,
                    "data_coverage": score.data_coverage,
                    "scoring_version": score.scoring_version,
                },
            )
        )
        await self._db.execute(stmt)
