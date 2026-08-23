"""Add deterministic confidence columns to research_reports

Revision ID: 0002
Revises: 0001
Create Date: 2024-01-02 00:00:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("research_reports") as batch_op:
        batch_op.add_column(sa.Column("research_confidence", sa.Float, nullable=True))
        batch_op.add_column(sa.Column("conf_evidence_quality", sa.Float, nullable=True))
        batch_op.add_column(sa.Column("conf_evidence_coverage", sa.Float, nullable=True))
        batch_op.add_column(sa.Column("conf_source_quality", sa.Float, nullable=True))
        batch_op.add_column(sa.Column("conf_data_freshness", sa.Float, nullable=True))
        batch_op.add_column(sa.Column("conf_analysis_consistency", sa.Float, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("research_reports") as batch_op:
        batch_op.drop_column("conf_analysis_consistency")
        batch_op.drop_column("conf_data_freshness")
        batch_op.drop_column("conf_source_quality")
        batch_op.drop_column("conf_evidence_coverage")
        batch_op.drop_column("conf_evidence_quality")
        batch_op.drop_column("research_confidence")
