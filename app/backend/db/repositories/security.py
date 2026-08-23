"""Security repository."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.backend.db.models.company import Company, Security


class SecurityRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_ticker(self, ticker: str) -> Security | None:
        result = await self._db.execute(
            select(Security)
            .where(Security.ticker == ticker, Security.valid_to.is_(None))
            .options(selectinload(Security.company))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_all(self) -> list[Security]:
        result = await self._db.execute(
            select(Security)
            .where(Security.valid_to.is_(None))
            .options(selectinload(Security.company))
            .order_by(Security.ticker)
        )
        return list(result.scalars().all())

    async def get_or_create(self, ticker: str, company: Company) -> Security:
        security = await self.get_by_ticker(ticker)
        if security is None:
            security = Security(ticker=ticker, company=company)
            self._db.add(security)
            await self._db.flush()
        return security
