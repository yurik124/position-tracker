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
