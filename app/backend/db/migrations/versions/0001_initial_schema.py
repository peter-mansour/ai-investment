"""Initial schema — all MVP tables + FTS5 filing_chunks_fts

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── companies ────────────────────────────────────────────────────────
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("cik", sa.String(20), unique=True),
        sa.Column("sector", sa.String(128)),
        sa.Column("industry", sa.String(128)),
        sa.Column("description", sa.Text),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_companies_cik", "companies", ["cik"])

    # ── securities ───────────────────────────────────────────────────────
    op.create_table(
        "securities",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("ticker", sa.String(16), nullable=False),
        sa.Column("exchange", sa.String(32)),
        sa.Column("currency", sa.String(8)),
        sa.Column("security_type", sa.String(32), default="equity"),
        sa.Column("valid_from", sa.Date),
        sa.Column("valid_to", sa.Date),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("ticker", "valid_from", name="uq_security_ticker_from"),
    )
    op.create_index("ix_securities_ticker", "securities", ["ticker"])

    # ── daily_prices ─────────────────────────────────────────────────────
    op.create_table(
        "daily_prices",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("security_id", sa.Integer, sa.ForeignKey("securities.id"), nullable=False),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("open", sa.Float),
        sa.Column("high", sa.Float),
        sa.Column("low", sa.Float),
        sa.Column("close", sa.Float, nullable=False),
        sa.Column("adjusted_close", sa.Float),
        sa.Column("volume", sa.Integer),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("security_id", "date", name="uq_daily_price_security_date"),
    )
    op.create_index("ix_daily_prices_security_date", "daily_prices", ["security_id", "date"])

    # ── financial_facts ──────────────────────────────────────────────────
    op.create_table(
        "financial_facts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("taxonomy", sa.String(32), nullable=False),
        sa.Column("concept", sa.String(256), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("value", sa.Float, nullable=False),
        sa.Column("period_start", sa.Date),
        sa.Column("period_end", sa.Date),
        sa.Column("instant_date", sa.Date),
        sa.Column("filed_at", sa.Date),
        sa.Column("available_at", sa.DateTime(timezone=True)),
        sa.Column("form", sa.String(16)),
        sa.Column("accession_number", sa.String(32)),
        sa.Column("frame", sa.String(32)),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_financial_facts_company_concept", "financial_facts", ["company_id", "concept"])
    op.create_index("ix_financial_facts_company_concept_period", "financial_facts", ["company_id", "concept", "period_end"])

    # ── financial_metrics ────────────────────────────────────────────────
    op.create_table(
        "financial_metrics",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("security_id", sa.Integer, sa.ForeignKey("securities.id"), nullable=False),
        sa.Column("as_of_date", sa.Date, nullable=False),
        sa.Column("metric_name", sa.String(64), nullable=False),
        sa.Column("metric_value", sa.Float),
        sa.Column("calculation_version", sa.String(32), default="mvp_v1"),
        sa.Column("coverage", sa.Float),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("security_id", "metric_name", "as_of_date", name="uq_financial_metric_security_name_date"),
    )
    op.create_index("ix_financial_metrics_security_name_date", "financial_metrics", ["security_id", "metric_name", "as_of_date"])

    # ── filings ──────────────────────────────────────────────────────────
    op.create_table(
        "filings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("accession_number", sa.String(32), nullable=False),
        sa.Column("form", sa.String(16), nullable=False),
        sa.Column("filing_date", sa.Date),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("period_start", sa.Date),
        sa.Column("period_end", sa.Date),
        sa.Column("primary_document", sa.String(256)),
        sa.Column("filing_url", sa.String(512)),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("retrieved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("company_id", "accession_number", name="uq_filing_company_accession"),
    )
    op.create_index("ix_filings_company_date", "filings", ["company_id", "filing_date"])

    # ── filing_chunks ────────────────────────────────────────────────────
    op.create_table(
        "filing_chunks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("filing_id", sa.Integer, sa.ForeignKey("filings.id"), nullable=False),
        sa.Column("chunk_index", sa.Integer, nullable=False),
        sa.Column("section", sa.String(64)),
        sa.Column("subsection", sa.String(128)),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("token_count", sa.Integer),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_filing_chunks_filing_index", "filing_chunks", ["filing_id", "chunk_index"])

    # ── FTS5 virtual table for filing chunk full-text search ─────────────
    op.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS filing_chunks_fts
        USING fts5(
            text,
            section,
            content='filing_chunks',
            content_rowid='id'
        )
        """
    )
    # Triggers to keep FTS5 in sync with filing_chunks
    op.execute(
        """
        CREATE TRIGGER filing_chunks_ai AFTER INSERT ON filing_chunks BEGIN
            INSERT INTO filing_chunks_fts(rowid, text, section)
            VALUES (new.id, new.text, new.section);
        END
        """
    )
    op.execute(
        """
        CREATE TRIGGER filing_chunks_ad AFTER DELETE ON filing_chunks BEGIN
            INSERT INTO filing_chunks_fts(filing_chunks_fts, rowid, text, section)
            VALUES ('delete', old.id, old.text, old.section);
        END
        """
    )
    op.execute(
        """
        CREATE TRIGGER filing_chunks_au AFTER UPDATE ON filing_chunks BEGIN
            INSERT INTO filing_chunks_fts(filing_chunks_fts, rowid, text, section)
            VALUES ('delete', old.id, old.text, old.section);
            INSERT INTO filing_chunks_fts(rowid, text, section)
            VALUES (new.id, new.text, new.section);
        END
        """
    )

    # ── quant_scores ─────────────────────────────────────────────────────
    op.create_table(
        "quant_scores",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("security_id", sa.Integer, sa.ForeignKey("securities.id"), nullable=False),
        sa.Column("as_of_date", sa.Date, nullable=False),
        sa.Column("growth_score", sa.Float),
        sa.Column("quality_score", sa.Float),
        sa.Column("financial_health_score", sa.Float),
        sa.Column("valuation_score", sa.Float),
        sa.Column("momentum_score", sa.Float),
        sa.Column("composite_score", sa.Float),
        sa.Column("data_coverage", sa.Float),
        sa.Column("scoring_version", sa.String(32), default="mvp_heuristic_v1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("security_id", "as_of_date", name="uq_quant_score_security_date"),
    )
    op.create_index("ix_quant_scores_security_date", "quant_scores", ["security_id", "as_of_date"])

    # ── research_runs ────────────────────────────────────────────────────
    op.create_table(
        "research_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("security_id", sa.Integer, sa.ForeignKey("securities.id"), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("provider", sa.String(32)),
        sa.Column("model", sa.String(64)),
        sa.Column("prompt_version", sa.String(32)),
        sa.Column("status", sa.String(16), default="queued"),
        sa.Column("error_message", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── research_reports ─────────────────────────────────────────────────
    op.create_table(
        "research_reports",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("research_run_id", sa.Integer, sa.ForeignKey("research_runs.id"), nullable=False, unique=True),
        sa.Column("ticker", sa.String(16), nullable=False),
        sa.Column("price_at_time", sa.Float),
        sa.Column("quant_score", sa.Float),
        sa.Column("structured_output", sa.Text),
        sa.Column("raw_output", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── research_evidence ────────────────────────────────────────────────
    op.create_table(
        "research_evidence",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("research_run_id", sa.Integer, sa.ForeignKey("research_runs.id"), nullable=False),
        sa.Column("filing_id", sa.Integer, sa.ForeignKey("filings.id")),
        sa.Column("chunk_id", sa.Integer, sa.ForeignKey("filing_chunks.id")),
        sa.Column("claim", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_research_evidence_run", "research_evidence", ["research_run_id"])


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS filing_chunks_au")
    op.execute("DROP TRIGGER IF EXISTS filing_chunks_ad")
    op.execute("DROP TRIGGER IF EXISTS filing_chunks_ai")
    op.execute("DROP TABLE IF EXISTS filing_chunks_fts")
    op.drop_table("research_evidence")
    op.drop_table("research_reports")
    op.drop_table("research_runs")
    op.drop_table("quant_scores")
    op.drop_table("filing_chunks")
    op.drop_table("filings")
    op.drop_table("financial_metrics")
    op.drop_table("financial_facts")
    op.drop_table("daily_prices")
    op.drop_table("securities")
    op.drop_table("companies")
