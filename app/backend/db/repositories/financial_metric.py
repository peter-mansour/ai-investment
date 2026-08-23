"""Financial metric repository."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backend.db.models.financial_metric import FinancialMetric


class FinancialMetricRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_latest_all(self, security_id: int) -> list[FinancialMetric]:
        """Return the single most-recent row per metric_name for this security."""
        # Subquery to get max as_of_date per metric
        from sqlalchemy import func
        subq = (
            select(
                FinancialMetric.metric_name,
                func.max(FinancialMetric.as_of_date).label("max_date"),
            )
            .where(FinancialMetric.security_id == security_id)
            .group_by(FinancialMetric.metric_name)
            .subquery()
        )
        result = await self._db.execute(
            select(FinancialMetric).join(
                subq,
                (FinancialMetric.metric_name == subq.c.metric_name)
                & (FinancialMetric.as_of_date == subq.c.max_date)
                & (FinancialMetric.security_id == security_id),
            )
        )
        return list(result.scalars().all())

    async def upsert(self, metric: FinancialMetric) -> None:
        from sqlalchemy.dialects.sqlite import insert
        stmt = (
            insert(FinancialMetric)
            .values(
                security_id=metric.security_id,
                as_of_date=metric.as_of_date,
                metric_name=metric.metric_name,
                metric_value=metric.metric_value,
                calculation_version=metric.calculation_version,
                coverage=metric.coverage,
            )
            .on_conflict_do_update(
                index_elements=["security_id", "metric_name", "as_of_date"],
                set_={"metric_value": metric.metric_value, "coverage": metric.coverage},
            )
        )
        await self._db.execute(stmt)
