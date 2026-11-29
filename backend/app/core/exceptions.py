"""Исключения приложения.

Все свои исключения наследуются от ``AppError``: обработчик в ``main.py``
превращает их в понятный JSON-ответ с текстом на русском.
"""


class AppError(Exception):
    """Базовое исключение приложения.

    Args:
        message: Текст ошибки для пользователя (на русском).
        status_code: HTTP-код ответа API.
    """

    status_code: int = 500

    def __init__(self, message: str, status_code: int | None = None) -> None:
        """Создаёт исключение с текстом и (необязательно) своим HTTP-кодом."""
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class ConfigError(AppError):
    """Неверная конфигурация (переменные окружения, файл .env)."""


class NotFoundError(AppError):
    """Запрошенный объект не найден."""

    status_code = 404


class ConflictError(AppError):
    """Объект с такими данными уже есть (например, проект с тем же названием)."""

    status_code = 409


class InvalidInputError(AppError):
    """Неверные данные от пользователя, которые не проверить схемой (например, домен)."""

    status_code = 422


class SecretNotSetError(AppError):
    """Секрет (например, ключ jsonseo) не задан."""

    status_code = 400


# --- Ошибки API jsonseo.ru ---


class JsonSeoError(AppError):
    """Базовая ошибка обращения к jsonseo.ru.

    Args:
        message: Текст ошибки для пользователя (на русском).
        status_code: HTTP-код ответа нашего API.
        upstream_status: HTTP-код, который вернул jsonseo (если был ответ).
    """

    status_code = 502

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        upstream_status: int | None = None,
    ) -> None:
        """Создаёт ошибку с кодом ответа jsonseo."""
        super().__init__(message, status_code)
        self.upstream_status = upstream_status


class JsonSeoInsufficientFundsError(JsonSeoError):
    """402 — на балансе jsonseo недостаточно средств. Проверки нужно остановить."""

    status_code = 402


class JsonSeoAuthError(JsonSeoError):
    """403 — ключ jsonseo не передан или неверен. Повтор бесполезен."""

    status_code = 400


class JsonSeoInvalidParamsError(JsonSeoError):
    """422 — не хватает параметра или значение недопустимо. Повтор бесполезен.

    Args:
        message: Текст ошибки.
        errors: Ошибки по параметрам из поля ``errors`` ответа jsonseo.
    """

    status_code = 422

    def __init__(self, message: str, errors: dict[str, list[str]] | None = None) -> None:
        """Создаёт ошибку с описанием неверных параметров."""
        super().__init__(message, upstream_status=422)
        self.errors = errors or {}


class JsonSeoRateLimitError(JsonSeoError):
    """429 — превышен лимит запросов, повторы исчерпаны."""

    status_code = 503


class JsonSeoUnavailableError(JsonSeoError):
    """502 / 503 / сетевой сбой — сервис недоступен, повторы исчерпаны."""

    status_code = 503


class JsonSeoResponseError(JsonSeoError):
    """Ответ jsonseo не удалось разобрать (неожиданный формат)."""
