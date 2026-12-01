"""Разовые быстрые проверки.

Ревизия: 0005
Предыдущая: 0004
Создана: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Создаёт таблицу быстрых проверок."""
    op.create_table(
        "quick_checks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("checked_at", sa.DateTime(), nullable=False),
        sa.Column("text", sa.String(length=400), nullable=False),
        sa.Column("engine", sa.String(length=32), nullable=False),
        sa.Column("device", sa.String(length=32), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("region_name", sa.String(length=200), nullable=False),
        sa.Column("depth_pages", sa.Integer(), nullable=False),
        sa.Column("ai", sa.Boolean(), nullable=False),
        sa.Column("ads", sa.Boolean(), nullable=False),
        sa.Column("cost", sa.String(length=32), nullable=False),
        sa.Column("organic_position", sa.Integer(), nullable=True),
        sa.Column("actual_position", sa.Integer(), nullable=True),
        sa.Column("url", sa.String(length=2048), nullable=True),
        sa.Column("site_urls", sa.JSON(), nullable=False),
        sa.Column("pages_paid", sa.Integer(), nullable=False),
        sa.Column("exhausted", sa.Boolean(), nullable=False),
        sa.Column("has_ai_answer", sa.Boolean(), nullable=False),
        sa.Column("cited_in_ai", sa.Boolean(), nullable=False),
        sa.Column("ads_count", sa.Integer(), nullable=False),
        sa.Column("site_in_ads", sa.Boolean(), nullable=False),
        sa.Column("format_version", sa.Integer(), nullable=False),
        sa.Column("snapshot", sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_quick_checks_project_id_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quick_checks")),
    )
    op.create_index(
        op.f("ix_quick_checks_project_id"), "quick_checks", ["project_id"], unique=False
    )


def downgrade() -> None:
    """Удаляет таблицу быстрых проверок."""
    op.drop_index(op.f("ix_quick_checks_project_id"), table_name="quick_checks")
    op.drop_table("quick_checks")
