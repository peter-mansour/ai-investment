"""Price repository."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backend.db.models.price import DailyPrice


class PriceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_latest(self, security_id: int) -> DailyPrice | None:
        result = await self._db.execute(
            select(DailyPrice)
            .where(DailyPrice.security_id == security_id)
            .order_by(DailyPrice.date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_year(self, security_id: int) -> list[DailyPrice]:
        since = date.today() - timedelta(days=365)
        result = await self._db.execute(
            select(DailyPrice)
            .where(DailyPrice.security_id == security_id, DailyPrice.date >= since)
            .order_by(DailyPrice.date.asc())
        )
        return list(result.scalars().all())

    async def get_all(self, security_id: int) -> list[DailyPrice]:
        result = await self._db.execute(
            select(DailyPrice)
            .where(DailyPrice.security_id == security_id)
            .order_by(DailyPrice.date.asc())
        )
        return list(result.scalars().all())

    async def upsert_batch(self, rows: list[DailyPrice]) -> None:
        """Insert price rows, ignoring duplicates."""
        from sqlalchemy.dialects.sqlite import insert
        if not rows:
            return
        data = [
            {
                "security_id": r.security_id,
                "date": r.date,
                "open": r.open,
                "high": r.high,
                "low": r.low,
                "close": r.close,
                "adjusted_close": r.adjusted_close,
                "volume": r.volume,
            }
            for r in rows
        ]
        stmt = insert(DailyPrice).values(data).on_conflict_do_nothing(
            index_elements=["security_id", "date"]
        )
        await self._db.execute(stmt)
