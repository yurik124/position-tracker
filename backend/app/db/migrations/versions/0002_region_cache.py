"""Кэш поиска регионов region_cache.

Ревизия: 0002
Предыдущая: 0001
Создана: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Создаёт таблицу region_cache."""
    op.create_table(
        "region_cache",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("engine", sa.String(length=16), nullable=False),
        sa.Column("lang", sa.String(length=8), nullable=False),
        sa.Column("query", sa.String(length=100), nullable=False),
        sa.Column("regions", sa.JSON(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_region_cache")),
        sa.UniqueConstraint("engine", "lang", "query", name=op.f("uq_region_cache_engine")),
    )


def downgrade() -> None:
    """Удаляет таблицу region_cache."""
    op.drop_table("region_cache")
