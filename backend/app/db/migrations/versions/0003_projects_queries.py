"""Проекты, профили проверки, запросы, группы, теги, приоритеты, модули.

Ревизия: 0003
Предыдущая: 0002
Создана: 2026-11-29
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Приоритеты по умолчанию (раздел 7.2): названия и число уровней меняются в интерфейсе.
DEFAULT_PRIORITIES = ("Высокий", "Средний", "Низкий")


def _timestamps() -> list[sa.Column[Any]]:
    """Столбцы created_at и updated_at."""
    return [
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    ]


def _project_fk(table: str) -> sa.ForeignKeyConstraint:
    """Внешний ключ на проект с каскадным удалением."""
    return sa.ForeignKeyConstraint(
        ["project_id"],
        ["projects.id"],
        name=op.f(f"fk_{table}_project_id_projects"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    """Создаёт таблицы и заполняет приоритеты по умолчанию."""
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("domain", sa.String(length=253), nullable=False),
        sa.Column("mirrors", sa.JSON(), nullable=False),
        sa.Column("include_subdomains", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projects")),
        sa.UniqueConstraint("name", name=op.f("uq_projects_name")),
    )

    priorities = op.create_table(
        "priorities",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_priorities")),
        sa.UniqueConstraint("name", name=op.f("uq_priorities_name")),
    )

    op.create_table(
        "check_profiles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("engine", sa.String(length=32), nullable=False),
        sa.Column("device", sa.String(length=32), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("region_name", sa.String(length=200), nullable=False),
        sa.Column("depth_pages", sa.Integer(), nullable=False),
        sa.Column("break_domain", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *_timestamps(),
        _project_fk("check_profiles"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_check_profiles")),
        sa.UniqueConstraint(
            "project_id",
            "engine",
            "device",
            "region_id",
            name=op.f("uq_check_profiles_project_id"),
        ),
    )
    op.create_index(
        op.f("ix_check_profiles_project_id"), "check_profiles", ["project_id"], unique=False
    )

    for table in ("query_groups", "tags"):
        name_length = 200 if table == "query_groups" else 100
        op.create_table(
            table,
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("project_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=name_length), nullable=False),
            *_timestamps(),
            _project_fk(table),
            sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
            sa.UniqueConstraint("project_id", "name", name=op.f(f"uq_{table}_project_id")),
        )
        op.create_index(op.f(f"ix_{table}_project_id"), table, ["project_id"], unique=False)

    op.create_table(
        "queries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.String(length=400), nullable=False),
        sa.Column("normalized_text", sa.String(length=400), nullable=False),
        sa.Column("group_id", sa.Integer(), nullable=True),
        sa.Column("priority_id", sa.Integer(), nullable=True),
        sa.Column("target_url", sa.String(length=2048), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        *_timestamps(),
        _project_fk("queries"),
        sa.ForeignKeyConstraint(
            ["group_id"],
            ["query_groups.id"],
            name=op.f("fk_queries_group_id_query_groups"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["priority_id"],
            ["priorities.id"],
            name=op.f("fk_queries_priority_id_priorities"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_queries")),
        sa.UniqueConstraint("project_id", "normalized_text", name=op.f("uq_queries_project_id")),
    )
    for column in ("project_id", "group_id", "priority_id"):
        op.create_index(op.f(f"ix_queries_{column}"), "queries", [column], unique=False)

    op.create_table(
        "query_tags",
        sa.Column("query_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["query_id"],
            ["queries.id"],
            name=op.f("fk_query_tags_query_id_queries"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], name=op.f("fk_query_tags_tag_id_tags"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("query_id", "tag_id", name=op.f("pk_query_tags")),
    )
    op.create_index(op.f("ix_query_tags_tag_id"), "query_tags", ["tag_id"], unique=False)

    op.create_table(
        "query_profiles",
        sa.Column("query_id", sa.Integer(), nullable=False),
        sa.Column("profile_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["query_id"],
            ["queries.id"],
            name=op.f("fk_query_profiles_query_id_queries"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["check_profiles.id"],
            name=op.f("fk_query_profiles_profile_id_check_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("query_id", "profile_id", name=op.f("pk_query_profiles")),
    )
    op.create_index(
        op.f("ix_query_profiles_profile_id"), "query_profiles", ["profile_id"], unique=False
    )

    op.create_table(
        "feature_settings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("scope_id", sa.Integer(), nullable=False),
        sa.Column("feature", sa.String(length=50), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feature_settings")),
        sa.UniqueConstraint("scope", "scope_id", "feature", name=op.f("uq_feature_settings_scope")),
    )

    # В БД даты хранятся в UTC без пояса (как пишет тип UTCDateTime).
    now = datetime.now(UTC).replace(tzinfo=None)
    op.bulk_insert(
        priorities,
        [
            {"name": name, "position": position, "created_at": now, "updated_at": now}
            for position, name in enumerate(DEFAULT_PRIORITIES)
        ],
    )


def downgrade() -> None:
    """Удаляет таблицы в обратном порядке."""
    op.drop_table("feature_settings")
    op.drop_index(op.f("ix_query_profiles_profile_id"), table_name="query_profiles")
    op.drop_table("query_profiles")
    op.drop_index(op.f("ix_query_tags_tag_id"), table_name="query_tags")
    op.drop_table("query_tags")
    for column in ("project_id", "group_id", "priority_id"):
        op.drop_index(op.f(f"ix_queries_{column}"), table_name="queries")
    op.drop_table("queries")
    for table in ("tags", "query_groups"):
        op.drop_index(op.f(f"ix_{table}_project_id"), table_name=table)
        op.drop_table(table)
    op.drop_index(op.f("ix_check_profiles_project_id"), table_name="check_profiles")
    op.drop_table("check_profiles")
    op.drop_table("priorities")
    op.drop_table("projects")
