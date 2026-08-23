"""Financial fact repository."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backend.db.models.financial_fact import FinancialFact


class FinancialFactRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_facts_for_concept(
        self, company_id: int, concept: str
    ) -> list[FinancialFact]:
        result = await self._db.execute(
            select(FinancialFact)
            .where(
                FinancialFact.company_id == company_id,
                FinancialFact.concept == concept,
            )
            .order_by(FinancialFact.period_end.desc())
        )
        return list(result.scalars().all())

    async def upsert_batch(self, facts: list[FinancialFact]) -> None:
        """Insert fact rows — skip duplicates identified by company/concept/period_end/accession."""
        from sqlalchemy.dialects.sqlite import insert
        if not facts:
            return
        for fact in facts:
            data = {
                "company_id": fact.company_id,
                "taxonomy": fact.taxonomy,
                "concept": fact.concept,
                "unit": fact.unit,
                "value": fact.value,
                "period_start": fact.period_start,
                "period_end": fact.period_end,
                "instant_date": fact.instant_date,
                "filed_at": fact.filed_at,
                "available_at": fact.available_at,
                "form": fact.form,
                "accession_number": fact.accession_number,
                "frame": fact.frame,
                "content_hash": fact.content_hash,
            }
            stmt = (
                insert(FinancialFact)
                .values(data)
                .on_conflict_do_nothing()
            )
            await self._db.execute(stmt)
