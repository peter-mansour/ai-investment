"""Price models."""
from __future__ import annotations

from datetime import date

from sqlalchemy import Date, Float, ForeignKey, Index, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class DailyPrice(Base, TimestampMixin):
    __tablename__ = "daily_prices"

    id: Mapped[int] = mapped_column(primary_key=True)
    security_id: Mapped[int] = mapped_column(ForeignKey("securities.id"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    adjusted_close: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[int | None] = mapped_column(Integer)

    security: Mapped["Security"] = relationship(back_populates="daily_prices")  # type: ignore[name-defined]

    __table_args__ = (
        UniqueConstraint("security_id", "date", name="uq_daily_price_security_date"),
        Index("ix_daily_prices_security_date", "security_id", "date"),
    )
