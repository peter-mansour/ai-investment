"""Research repository."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.backend.db.models.research import ResearchRun


class ResearchRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_run(self, run_id: int) -> ResearchRun | None:
        result = await self._db.execute(
            select(ResearchRun)
            .where(ResearchRun.id == run_id)
            .options(
                selectinload(ResearchRun.report),
                selectinload(ResearchRun.evidence),
            )
        )
        return result.scalar_one_or_none()

    async def get_latest_completed(self, security_id: int) -> ResearchRun | None:
        result = await self._db.execute(
            select(ResearchRun)
            .where(
                ResearchRun.security_id == security_id,
                ResearchRun.status == "completed",
            )
            .options(
                selectinload(ResearchRun.report),
                selectinload(ResearchRun.evidence),
            )
            .order_by(ResearchRun.requested_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
