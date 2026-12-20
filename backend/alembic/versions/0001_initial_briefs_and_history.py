"""Initial briefs and brief_generations tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-20
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "briefs",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column("latest_response_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_briefs_source_sha256", "briefs", ["source_sha256"], unique=False)

    op.create_table(
        "brief_generations",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("brief_id", sa.String(length=36), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("generation_status", sa.String(length=32), nullable=False),
        sa.Column("response_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["brief_id"], ["briefs.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_brief_generations_brief_id",
        "brief_generations",
        ["brief_id"],
        unique=False,
    )
    op.create_index(
        "ix_brief_generations_brief_created",
        "brief_generations",
        ["brief_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_brief_generations_brief_created", table_name="brief_generations")
    op.drop_index("ix_brief_generations_brief_id", table_name="brief_generations")
    op.drop_table("brief_generations")
    op.drop_index("ix_briefs_source_sha256", table_name="briefs")
    op.drop_table("briefs")
