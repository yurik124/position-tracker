"""ORM-модели SQLAlchemy.

Каждую новую модель нужно импортировать здесь — так Alembic видит её
при автогенерации миграций.
"""

from app.models.app_setting import AppSetting

__all__ = ["AppSetting"]
