"""Database initialisation — runs Alembic migrations on startup."""
from __future__ import annotations

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config

logger = logging.getLogger(__name__)


async def init_db() -> None:
    """Apply any pending Alembic migrations, creating the DB file if needed."""
    Path("data").mkdir(exist_ok=True)
    alembic_cfg = Config("alembic.ini")
    # Run synchronously — startup happens once, brief blocking is acceptable
    import asyncio
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _run_upgrade, alembic_cfg)


def _run_upgrade(cfg: Config) -> None:
    try:
        command.upgrade(cfg, "head")
        logger.info("Alembic migrations applied.")
    except Exception as exc:
        logger.error("Alembic migration failed: %s", exc)
        raise
