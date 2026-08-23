"""Filing repository."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.backend.db.models.filing import Filing, FilingChunk


class FilingRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_company(self, company_id: int) -> list[Filing]:
        result = await self._db.execute(
            select(Filing)
            .where(Filing.company_id == company_id)
            .order_by(Filing.filing_date.desc())
        )
        return list(result.scalars().all())

    async def get_latest_by_form(self, company_id: int, form: str) -> Filing | None:
        result = await self._db.execute(
            select(Filing)
            .where(Filing.company_id == company_id, Filing.form == form)
            .order_by(Filing.filing_date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_by_accession(self, company_id: int, accession: str) -> Filing | None:
        result = await self._db.execute(
            select(Filing)
            .where(Filing.company_id == company_id, Filing.accession_number == accession)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def upsert(self, filing: Filing) -> Filing:
        existing = await self.get_by_accession(filing.company_id, filing.accession_number)
        if existing:
            return existing
        self._db.add(filing)
        await self._db.flush()
        return filing

    async def get_chunks_fts(
        self, query: str, filing_ids: list[int], limit: int = 10
    ) -> list[FilingChunk]:
        """Full-text search over filing chunks using FTS5."""
        from sqlalchemy import text
        if not filing_ids:
            return []
        placeholders = ",".join(str(i) for i in filing_ids)
        sql = text(
            f"""
            SELECT fc.*
            FROM filing_chunks fc
            JOIN filing_chunks_fts fts ON fts.rowid = fc.id
            WHERE filing_chunks_fts MATCH :query
              AND fc.filing_id IN ({placeholders})
            ORDER BY rank
            LIMIT :limit
            """
        )
        result = await self._db.execute(sql, {"query": query, "limit": limit})
        rows = result.mappings().all()
        # Convert to ORM objects
        chunks = []
        for row in rows:
            chunk = FilingChunk(**dict(row))
            chunks.append(chunk)
        return chunks
