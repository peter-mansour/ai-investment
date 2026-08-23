"""Filing and filing chunk models."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Filing(Base, TimestampMixin):
    __tablename__ = "filings"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    accession_number: Mapped[str] = mapped_column(String(32), nullable=False)
    form: Mapped[str] = mapped_column(String(16), nullable=False)       # "10-K", "10-Q"
    filing_date: Mapped[date | None] = mapped_column(Date)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    primary_document: Mapped[str | None] = mapped_column(String(256))
    filing_url: Mapped[str | None] = mapped_column(String(512))
    content_hash: Mapped[str | None] = mapped_column(String(64))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    company: Mapped["Company"] = relationship(back_populates="filings")  # type: ignore[name-defined]
    chunks: Mapped[list["FilingChunk"]] = relationship(back_populates="filing", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("company_id", "accession_number", name="uq_filing_company_accession"),
        Index("ix_filings_company_date", "company_id", "filing_date"),
    )


class FilingChunk(Base, TimestampMixin):
    """Text chunk extracted from a filing, indexed in FTS5."""

    __tablename__ = "filing_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    filing_id: Mapped[int] = mapped_column(ForeignKey("filings.id"), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[str | None] = mapped_column(String(64))     # "Item 1", "Item 1A", etc.
    subsection: Mapped[str | None] = mapped_column(String(128))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(Integer)
    content_hash: Mapped[str | None] = mapped_column(String(64))

    filing: Mapped["Filing"] = relationship(back_populates="chunks")

    __table_args__ = (
        Index("ix_filing_chunks_filing_index", "filing_id", "chunk_index"),
    )
