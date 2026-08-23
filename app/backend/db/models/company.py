"""Company and Security models."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Company(Base, TimestampMixin):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    cik: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    sector: Mapped[str | None] = mapped_column(String(128))
    industry: Mapped[str | None] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    securities: Mapped[list["Security"]] = relationship(back_populates="company")
    filings: Mapped[list["Filing"]] = relationship(back_populates="company")  # type: ignore[name-defined]


class Security(Base, TimestampMixin):
    __tablename__ = "securities"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    exchange: Mapped[str | None] = mapped_column(String(32))
    currency: Mapped[str | None] = mapped_column(String(8))
    security_type: Mapped[str] = mapped_column(String(32), default="equity")
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    company: Mapped["Company"] = relationship(back_populates="securities")
    daily_prices: Mapped[list["DailyPrice"]] = relationship(back_populates="security")  # type: ignore[name-defined]
    financial_metrics: Mapped[list["FinancialMetric"]] = relationship(back_populates="security")  # type: ignore[name-defined]
    quant_scores: Mapped[list["QuantScore"]] = relationship(back_populates="security")  # type: ignore[name-defined]
    research_runs: Mapped[list["ResearchRun"]] = relationship(back_populates="security")  # type: ignore[name-defined]

    __table_args__ = (UniqueConstraint("ticker", "valid_from", name="uq_security_ticker_from"),)
