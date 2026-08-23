"""Company repository."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.backend.db.models.company import Company


class CompanyRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_cik(self, cik: str) -> Company | None:
        result = await self._db.execute(
            select(Company).where(Company.cik == cik).limit(1)
        )
        return result.scalar_one_or_none()

    async def get_by_ticker(self, ticker: str) -> Company | None:
        from app.backend.db.models.company import Security
        result = await self._db.execute(
            select(Company)
            .join(Security, Security.company_id == Company.id)
            .where(Security.ticker == ticker, Security.valid_to.is_(None))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def upsert(self, cik: str | None, name: str, **kwargs) -> Company:
        company = await self.get_by_cik(cik) if cik else None
        if company is None:
            company = Company(cik=cik, name=name, **kwargs)
            self._db.add(company)
            await self._db.flush()
        else:
            company.name = name
            for k, v in kwargs.items():
                setattr(company, k, v)
            await self._db.flush()
        return company
