"""Тесты моделей проектов, профилей, запросов и модулей (миграция 0003)."""

import sqlite3
from contextlib import closing
from enum import StrEnum

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine as create_sync_engine
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.clients.search_engine import Device, SearchEngine
from app.core.config import Settings
from app.db.base import Base
from app.db.migrate import build_alembic_config, upgrade_database
from app.db.types import StrEnumType
from app.models import (
    CheckProfile,
    FeatureScope,
    FeatureSetting,
    Priority,
    Project,
    Query,
    QueryGroup,
    QuerySource,
    Tag,
)


def _project(name: str = "Сайт") -> Project:
    return Project(name=name, domain="example.ru", mirrors=["example.com"])


def _profile(project: Project, region_id: int = 213) -> CheckProfile:
    return CheckProfile(
        project=project,
        name="Яндекс, ПК, Москва",
        engine=SearchEngine.YANDEX,
        device=Device.DESKTOP,
        region_id=region_id,
        region_name="Москва",
        depth_pages=10,
    )


async def _count(session: AsyncSession, model: type[Base]) -> int:
    return (await session.execute(select(func.count()).select_from(model))).scalar_one()


def test_migrations_match_models(migrated_settings: Settings) -> None:
    # Миграции пишутся вручную — проверяем, что схема БД совпадает с моделями.
    engine = create_sync_engine(f"sqlite:///{migrated_settings.database_path}")
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(connection, opts={"compare_type": True})
            diff = compare_metadata(context, Base.metadata)
    finally:
        engine.dispose()

    assert diff == []


def test_downgrade_and_upgrade_again(migrated_settings: Settings) -> None:
    command.downgrade(build_alembic_config(migrated_settings), "0002")
    upgrade_database(migrated_settings)

    with closing(sqlite3.connect(migrated_settings.database_path)) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
    assert {"projects", "queries", "check_profiles", "feature_settings"} <= tables


async def test_default_priorities(db_session: AsyncSession) -> None:
    rows = (await db_session.execute(select(Priority).order_by(Priority.position))).scalars()

    assert [row.name for row in rows] == ["Высокий", "Средний", "Низкий"]


async def test_query_with_tags_and_profiles(db_session: AsyncSession) -> None:
    project = _project()
    profile = _profile(project)
    group = QueryGroup(project=project, name="Ноутбуки")
    tag = Tag(project=project, name="коммерция")
    query = Query(
        project=project,
        text="Купить ноутбук",
        normalized_text="купить ноутбук",
        group=group,
        target_url="https://example.ru/notebooks/",
        tags=[tag],
        profiles=[profile],
    )
    db_session.add(query)
    await db_session.commit()
    db_session.expunge_all()

    statement = select(Query).options(selectinload(Query.tags), selectinload(Query.profiles))
    loaded = (await db_session.execute(statement)).scalar_one()

    assert loaded.source is QuerySource.MANUAL
    assert [t.name for t in loaded.tags] == ["коммерция"]
    assert loaded.profiles[0].engine is SearchEngine.YANDEX
    assert loaded.profiles[0].device is Device.DESKTOP
    assert loaded.profiles[0].break_domain is False


async def test_duplicate_query_rejected(db_session: AsyncSession) -> None:
    project = _project()
    db_session.add_all(
        [
            Query(project=project, text="Ноутбук", normalized_text="ноутбук"),
            Query(project=project, text="ноутбук ", normalized_text="ноутбук"),
        ]
    )

    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_duplicate_profile_rejected(db_session: AsyncSession) -> None:
    project = _project()
    db_session.add_all([_profile(project), _profile(project)])

    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_delete_group_keeps_queries(db_session: AsyncSession) -> None:
    project = _project()
    group = QueryGroup(project=project, name="Группа")
    query = Query(project=project, text="запрос", normalized_text="запрос", group=group)
    db_session.add(query)
    await db_session.commit()

    await db_session.delete(group)
    await db_session.commit()
    await db_session.refresh(query)

    assert query.group_id is None


async def test_delete_project_cascades(db_session: AsyncSession) -> None:
    project = _project()
    tag = Tag(project=project, name="тег")
    db_session.add(
        Query(
            project=project,
            text="запрос",
            normalized_text="запрос",
            group=QueryGroup(project=project, name="Группа"),
            tags=[tag],
            profiles=[_profile(project)],
        )
    )
    await db_session.commit()

    await db_session.delete(project)
    await db_session.commit()

    for model in (Query, QueryGroup, Tag, CheckProfile):
        assert await _count(db_session, model) == 0


async def test_feature_setting_unique(db_session: AsyncSession) -> None:
    db_session.add_all(
        [
            FeatureSetting(scope=FeatureScope.PROJECT, scope_id=1, feature="ads", enabled=True),
            FeatureSetting(scope=FeatureScope.PROJECT, scope_id=1, feature="ads", enabled=False),
        ]
    )

    with pytest.raises(IntegrityError):
        await db_session.commit()


class _Color(StrEnum):
    RED = "red"


class TestStrEnumType:
    type_ = StrEnumType(_Color)
    dialect = create_sync_engine("sqlite://").dialect

    def test_bind_and_result(self) -> None:
        assert self.type_.process_bind_param(_Color.RED, self.dialect) == "red"
        assert self.type_.process_result_value("red", self.dialect) is _Color.RED

    def test_none(self) -> None:
        assert self.type_.process_bind_param(None, self.dialect) is None
        assert self.type_.process_result_value(None, self.dialect) is None

    def test_unknown_value(self) -> None:
        with pytest.raises(ValueError, match="blue"):
            self.type_.process_result_value("blue", self.dialect)
