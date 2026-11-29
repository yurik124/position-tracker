"""Модули-переключатели (раздел 6 инструкции): перечисления.

Описания, значения по умолчанию и расчёт итогового значения — в
``app.services.features``.
"""

from enum import StrEnum


class Feature(StrEnum):
    """Модуль, который можно включить или выключить."""

    AI_ANSWERS = "ai_answers"  # ИИ-ответы (ai=1)
    FREQUENCY_BASE = "frequency_base"  # Частота (Вордстат, base)
    FREQUENCY_PHRASE = "frequency_phrase"  # "Частота" (phrase)
    FREQUENCY_EXACT = "frequency_exact"  # "!Частота" (exact)
    SEASONALITY = "seasonality"  # Сезонность (/wordstat/graph)
    ADS = "ads"  # Реклама (ads=1)
    SERP_FEATURES = "serp_features"  # Колдунщики (all=1)
    DISCOVERY = "discovery"  # Сбор новых запросов
    PAGE_AUDIT = "page_audit"  # Аудит целевых страниц
    CLOUD_BACKUP = "cloud_backup"  # Облачный бэкап
    MCP_SERVER = "mcp_server"  # MCP-сервер


class FeatureScope(StrEnum):
    """Уровень, на котором задано значение модуля (от общего к частному)."""

    GLOBAL = "global"
    PROJECT = "project"
    PROFILE = "profile"
    QUERY_GROUP = "query_group"  # только для частотности (этап 6)


class FeatureSource(StrEnum):
    """Откуда взято итоговое значение модуля."""

    DEFAULT = "default"  # значение по умолчанию, нигде не задано
    GLOBAL = "global"
    PROJECT = "project"
    PROFILE = "profile"
    QUERY_GROUP = "query_group"
