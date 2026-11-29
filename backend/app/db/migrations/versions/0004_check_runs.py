"""Запуски проверок, задачи, результаты позиций, снимки выдачи.

Ревизия: 0004
Предыдущая: 0003
Создана: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    """Внешний ключ с каскадным удалением."""
    return sa.ForeignKeyConstraint(
        [column],
        [f"{target}.id"],
        name=op.f(f"fk_{table}_{column}_{target}"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    """Создаёт таблицы запусков и результатов."""
    op.create_table(
        "check_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("run_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("estimate_low", sa.String(length=32), nullable=False),
        sa.Column("estimate_high", sa.String(length=32), nullable=False),
        sa.Column("actual_cost", sa.String(length=32), nullable=False),
        sa.Column("tasks_total", sa.Integer(), nullable=False),
        sa.Column("tasks_done", sa.Integer(), nullable=False),
        sa.Column("tasks_failed", sa.Integer(), nullable=False),
        sa.Column("error", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        _fk("check_runs", "project_id", "projects"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_check_runs")),
    )
    op.create_index(op.f("ix_check_runs_project_id"), "check_runs", ["project_id"], unique=False)

    op.create_table(
        "check_tasks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("query_id", sa.Integer(), nullable=False),
        sa.Column("profile_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("depth_pages", sa.Integer(), nullable=False),
        sa.Column("ai", sa.Boolean(), nullable=False),
        sa.Column("ads", sa.Boolean(), nullable=False),
        sa.Column("cost", sa.String(length=32), nullable=True),
        sa.Column("error", sa.String(length=1000), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        _fk("check_tasks", "run_id", "check_runs"),
        _fk("check_tasks", "query_id", "queries"),
        _fk("check_tasks", "profile_id", "check_profiles"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_check_tasks")),
        sa.UniqueConstraint("run_id", "query_id", "profile_id", name=op.f("uq_check_tasks_run_id")),
    )
    for column in ("query_id", "profile_id"):
        op.create_index(op.f(f"ix_check_tasks_{column}"), "check_tasks", [column], unique=False)

    op.create_table(
        "position_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("query_id", sa.Integer(), nullable=False),
        sa.Column("profile_id", sa.Integer(), nullable=False),
        sa.Column("checked_at", sa.DateTime(), nullable=False),
        sa.Column("organic_position", sa.Integer(), nullable=True),
        sa.Column("actual_position", sa.Integer(), nullable=True),
        sa.Column("url", sa.String(length=2048), nullable=True),
        sa.Column("site_urls", sa.JSON(), nullable=False),
        sa.Column("depth_pages", sa.Integer(), nullable=False),
        sa.Column("pages_paid", sa.Integer(), nullable=False),
        sa.Column("exhausted", sa.Boolean(), nullable=False),
        sa.Column("has_ai_answer", sa.Boolean(), nullable=False),
        sa.Column("cited_in_ai", sa.Boolean(), nullable=False),
        sa.Column("ads_count", sa.Integer(), nullable=False),
        sa.Column("site_in_ads", sa.Boolean(), nullable=False),
        _fk("position_results", "run_id", "check_runs"),
        _fk("position_results", "task_id", "check_tasks"),
        _fk("position_results", "query_id", "queries"),
        _fk("position_results", "profile_id", "check_profiles"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_position_results")),
        sa.UniqueConstraint("task_id", name=op.f("uq_position_results_task_id")),
    )
    op.create_index(
        "ix_position_results_query_profile_checked",
        "position_results",
        ["query_id", "profile_id", "checked_at"],
        unique=False,
    )
    for column in ("run_id", "profile_id"):
        op.create_index(
            op.f(f"ix_position_results_{column}"), "position_results", [column], unique=False
        )

    op.create_table(
        "serp_snapshots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("result_id", sa.Integer(), nullable=False),
        sa.Column("format_version", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        _fk("serp_snapshots", "result_id", "position_results"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_serp_snapshots")),
        sa.UniqueConstraint("result_id", name=op.f("uq_serp_snapshots_result_id")),
    )


def downgrade() -> None:
    """Удаляет таблицы в обратном порядке."""
    op.drop_table("serp_snapshots")
    for column in ("run_id", "profile_id"):
        op.drop_index(op.f(f"ix_position_results_{column}"), table_name="position_results")
    op.drop_index("ix_position_results_query_profile_checked", table_name="position_results")
    op.drop_table("position_results")
    for column in ("query_id", "profile_id"):
        op.drop_index(op.f(f"ix_check_tasks_{column}"), table_name="check_tasks")
    op.drop_table("check_tasks")
    op.drop_index(op.f("ix_check_runs_project_id"), table_name="check_runs")
    op.drop_table("check_runs")
