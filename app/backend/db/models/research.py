"""Research run, report, and evidence models."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class ResearchRun(Base, TimestampMixin):
    """Tracks a single AI research generation request."""

    __tablename__ = "research_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    security_id: Mapped[int] = mapped_column(ForeignKey("securities.id"), nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provider: Mapped[str | None] = mapped_column(String(32))            # "gemini"
    model: Mapped[str | None] = mapped_column(String(64))
    prompt_version: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="queued")   # queued|running|completed|failed
    error_message: Mapped[str | None] = mapped_column(Text)

    security: Mapped["Security"] = relationship(back_populates="research_runs")  # type: ignore[name-defined]
    report: Mapped["ResearchReport | None"] = relationship(back_populates="run", uselist=False)
    evidence: Mapped[list["ResearchEvidence"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class ResearchReport(Base, TimestampMixin):
    """Structured AI research output for one run."""

    __tablename__ = "research_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    research_run_id: Mapped[int] = mapped_column(
        ForeignKey("research_runs.id"), nullable=False, unique=True
    )
    ticker: Mapped[str] = mapped_column(String(16), nullable=False)
    price_at_time: Mapped[float | None] = mapped_column(Float)
    quant_score: Mapped[float | None] = mapped_column(Float)
    structured_output: Mapped[str | None] = mapped_column(Text)         # full JSON
    raw_output: Mapped[str | None] = mapped_column(Text)

    # Deterministic confidence (0.0–1.0) — calculated post-Gemini, never AI-self-reported
    research_confidence: Mapped[float | None] = mapped_column(Float)
    conf_evidence_quality: Mapped[float | None] = mapped_column(Float)    # 30% weight
    conf_evidence_coverage: Mapped[float | None] = mapped_column(Float)   # 25% weight
    conf_source_quality: Mapped[float | None] = mapped_column(Float)      # 20% weight
    conf_data_freshness: Mapped[float | None] = mapped_column(Float)      # 15% weight
    conf_analysis_consistency: Mapped[float | None] = mapped_column(Float) # 10% weight

    run: Mapped["ResearchRun"] = relationship(back_populates="report")


class ResearchEvidence(Base, TimestampMixin):
    """Links an AI claim back to a specific filing chunk."""

    __tablename__ = "research_evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    research_run_id: Mapped[int] = mapped_column(ForeignKey("research_runs.id"), nullable=False)
    filing_id: Mapped[int | None] = mapped_column(ForeignKey("filings.id"))
    chunk_id: Mapped[int | None] = mapped_column(ForeignKey("filing_chunks.id"))
    claim: Mapped[str | None] = mapped_column(Text)

    run: Mapped["ResearchRun"] = relationship(back_populates="evidence")

    __table_args__ = (
        Index("ix_research_evidence_run", "research_run_id"),
    )
