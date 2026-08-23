"""Quant score model."""
from __future__ import annotations

from datetime import date

from sqlalchemy import Date, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class QuantScore(Base, TimestampMixin):
    __tablename__ = "quant_scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    security_id: Mapped[int] = mapped_column(ForeignKey("securities.id"), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    growth_score: Mapped[float | None] = mapped_column(Float)
    quality_score: Mapped[float | None] = mapped_column(Float)
    financial_health_score: Mapped[float | None] = mapped_column(Float)
    valuation_score: Mapped[float | None] = mapped_column(Float)
    momentum_score: Mapped[float | None] = mapped_column(Float)
    composite_score: Mapped[float | None] = mapped_column(Float)
    data_coverage: Mapped[float | None] = mapped_column(Float)          # 0.0–1.0
    scoring_version: Mapped[str] = mapped_column(String(32), default="mvp_heuristic_v1")

    security: Mapped["Security"] = relationship(back_populates="quant_scores")  # type: ignore[name-defined]

    __table_args__ = (
        UniqueConstraint("security_id", "as_of_date", name="uq_quant_score_security_date"),
        Index("ix_quant_scores_security_date", "security_id", "as_of_date"),
    )
