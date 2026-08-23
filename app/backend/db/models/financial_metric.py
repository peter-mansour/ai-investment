"""Derived financial metrics model."""
from __future__ import annotations

from datetime import date

from sqlalchemy import Date, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class FinancialMetric(Base, TimestampMixin):
    """Derived metric calculated from FinancialFact rows (e.g. ROIC, P/E, FCF yield)."""

    __tablename__ = "financial_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    security_id: Mapped[int] = mapped_column(ForeignKey("securities.id"), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_value: Mapped[float | None] = mapped_column(Float)          # NULL = unavailable
    calculation_version: Mapped[str] = mapped_column(String(32), default="mvp_v1")
    coverage: Mapped[float | None] = mapped_column(Float)              # 0.0–1.0

    security: Mapped["Security"] = relationship(back_populates="financial_metrics")  # type: ignore[name-defined]

    __table_args__ = (
        UniqueConstraint(
            "security_id", "metric_name", "as_of_date",
            name="uq_financial_metric_security_name_date",
        ),
        Index("ix_financial_metrics_security_name_date", "security_id", "metric_name", "as_of_date"),
    )
