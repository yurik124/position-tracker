"""ORM-модели SQLAlchemy.

Каждую новую модель нужно импортировать здесь — так Alembic видит её
при автогенерации миграций.
"""

from app.core.features import FeatureScope
from app.models.app_setting import AppSetting
from app.models.check import (
    CheckRun,
    CheckRunStatus,
    CheckRunType,
    CheckTask,
    CheckTaskStatus,
    PositionResult,
    SerpSnapshot,
)
from app.models.check_profile import CheckProfile
from app.models.feature_setting import FeatureSetting
from app.models.priority import Priority
from app.models.project import Project
from app.models.query import Query, QueryGroup, QuerySource, Tag, query_profiles, query_tags
from app.models.quick_check import QuickCheck
from app.models.region_cache import RegionCache

__all__ = [
    "AppSetting",
    "CheckProfile",
    "CheckRun",
    "CheckRunStatus",
    "CheckRunType",
    "CheckTask",
    "CheckTaskStatus",
    "FeatureScope",
    "FeatureSetting",
    "PositionResult",
    "Priority",
    "Project",
    "Query",
    "QueryGroup",
    "QuerySource",
    "QuickCheck",
    "RegionCache",
    "SerpSnapshot",
    "Tag",
    "query_profiles",
    "query_tags",
]
