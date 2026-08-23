"""SEC financial facts model."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class FinancialFact(Base, TimestampMixin):
    """Raw XBRL fact from SEC EDGAR — staging layer before metric calculation."""

    __tablename__ = "financial_facts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    taxonomy: Mapped[str] = mapped_column(String(32), nullable=False)   # e.g. "us-gaap"
    concept: Mapped[str] = mapped_column(String(256), nullable=False)   # e.g. "Revenues"
    unit: Mapped[str] = mapped_column(String(32), nullable=False)       # e.g. "USD"
    value: Mapped[float] = mapped_column(Float, nullable=False)
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    instant_date: Mapped[date | None] = mapped_column(Date)
    filed_at: Mapped[date | None] = mapped_column(Date)
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    form: Mapped[str | None] = mapped_column(String(16))                # "10-K", "10-Q"
    accession_number: Mapped[str | None] = mapped_column(String(32))
    frame: Mapped[str | None] = mapped_column(String(32))
    content_hash: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (
        Index("ix_financial_facts_company_concept", "company_id", "concept"),
        Index("ix_financial_facts_company_concept_period", "company_id", "concept", "period_end"),
    )
