"""HTTP-транспорт jsonseo.ru: авторизация, параллельность, повторы, разбор ошибок.

Знает только протокол (адрес, заголовки, коды ответов), но не смысл методов.
Параметры отправляются POST-формой (``application/x-www-form-urlencoded``) —
так длинные запросы не упираются в лимит длины URL.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from types import TracebackType
from typing import Any, Protocol, Self

import httpx2
from pydantic import SecretStr
from tenacity import AsyncRetrying, RetryCallState, retry_if_exception_type, stop_after_attempt

from app.core.constants import (
    JSONSEO_BACKOFF_INITIAL_SECONDS,
    JSONSEO_BACKOFF_MAX_SECONDS,
    JSONSEO_BASE_URL,
    JSONSEO_CONNECT_TIMEOUT_SECONDS,
    JSONSEO_DEFAULT_CONCURRENCY,
    JSONSEO_MAX_ATTEMPTS,
    JSONSEO_RETRY_AFTER_DEFAULT_SECONDS,
    JSONSEO_RETRY_AFTER_MAX_SECONDS,
    JSONSEO_TIMEOUT_SECONDS,
)
from app.core.exceptions import (
    JsonSeoAuthError,
    JsonSeoError,
    JsonSeoInsufficientFundsError,
    JsonSeoInvalidParamsError,
    JsonSeoRateLimitError,
    JsonSeoResponseError,
    JsonSeoUnavailableError,
)
from app.core.version import __version__

logger = logging.getLogger(__name__)

# Значение параметра запроса: None — не передавать, bool — 1/0.
ParamValue = str | int | bool | None
ApiKeyProvider = Callable[[], SecretStr]
SleepFunc = Callable[[float], Awaitable[None]]

# Коды, при которых запрос повторяется: лимит и временная недоступность.
_RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})
_USER_AGENT = f"position-tracker/{__version__}"


class JsonSeoRequester(Protocol):
    """Тот, кто умеет выполнить метод API (транспорт или подмена в тестах)."""

    async def request(
        self,
        path: str,
        params: Mapping[str, ParamValue],
        *,
        read_timeout: float = JSONSEO_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        """Выполняет метод API и возвращает JSON-ответ."""
        ...


class _RetryableError(Exception):
    """Временная ошибка: запрос стоит повторить.

    Args:
        final: Ошибка для пользователя, если повторы закончатся.
        retry_after: Сколько ждать перед повтором (из ``Retry-After``), секунды.
    """

    def __init__(self, final: JsonSeoError, retry_after: float | None = None) -> None:
        """Создаёт временную ошибку."""
        super().__init__(final.message)
        self.final = final
        self.retry_after = retry_after


def encode_params(params: Mapping[str, ParamValue]) -> dict[str, str]:
    """Готовит параметры для формы: ``None`` убирается, ``bool`` → ``1``/``0``.

    Args:
        params: Параметры метода.

    Returns:
        Параметры-строки.
    """
    encoded: dict[str, str] = {}
    for name, value in params.items():
        if value is None:
            continue
        if isinstance(value, bool):
            encoded[name] = "1" if value else "0"
        else:
            encoded[name] = str(value)
    return encoded


def parse_retry_after(value: str | None) -> float:
    """Разбирает заголовок ``Retry-After`` (число секунд).

    Args:
        value: Значение заголовка или ``None``.

    Returns:
        Секунды ожидания; если заголовка нет или он не число — значение по умолчанию.
    """
    if value is None:
        return JSONSEO_RETRY_AFTER_DEFAULT_SECONDS
    try:
        seconds = float(value.strip())
    except ValueError:
        return JSONSEO_RETRY_AFTER_DEFAULT_SECONDS
    return max(seconds, 0.0)


def _error_details(response: httpx2.Response) -> tuple[str | None, dict[str, list[str]]]:
    """Достаёт ``message`` и ``errors`` из JSON-ошибки (если ответ — JSON)."""
    try:
        body = response.json()
    except ValueError:
        return None, {}
    if not isinstance(body, dict):
        return None, {}
    message = body.get("message")
    raw_errors = body.get("errors")
    errors: dict[str, list[str]] = {}
    if isinstance(raw_errors, dict):
        for field, value in raw_errors.items():
            items = value if isinstance(value, list) else [value]
            errors[str(field)] = [str(item) for item in items]
    return (str(message) if message else None), errors


def _error_for_status(response: httpx2.Response) -> JsonSeoError | _RetryableError:
    """Превращает ответ с ошибкой в исключение (временное или окончательное)."""
    status = response.status_code
    message, errors = _error_details(response)
    suffix = f": {message}" if message else ""
    if status == 402:
        return JsonSeoInsufficientFundsError(
            "На балансе jsonseo недостаточно средств. Пополните баланс.", upstream_status=status
        )
    if status == 403:
        return JsonSeoAuthError(
            "Ключ API jsonseo не передан или неверен. Проверьте ключ в «Настройках».",
            upstream_status=status,
        )
    if status == 422:
        return JsonSeoInvalidParamsError(f"jsonseo отклонил параметры{suffix}", errors)
    if status == 429:
        retry_after = parse_retry_after(response.headers.get("Retry-After"))
        final = JsonSeoRateLimitError(
            "Превышен лимит запросов к jsonseo. Попробуйте позже.", upstream_status=status
        )
        if retry_after > JSONSEO_RETRY_AFTER_MAX_SECONDS:
            return final
        return _RetryableError(final, retry_after)
    if status in _RETRYABLE_STATUSES:
        return _RetryableError(
            JsonSeoUnavailableError(
                f"Сервис jsonseo временно недоступен (код {status}){suffix}",
                upstream_status=status,
            )
        )
    return JsonSeoError(f"Ошибка jsonseo (код {status}){suffix}", upstream_status=status)


class JsonSeoTransport:
    """Отправка запросов к jsonseo.ru.

    Ограничивает число одновременных запросов, повторяет запрос при 429
    (ждёт ``Retry-After``), 5xx и сетевых сбоях (экспоненциальная задержка).
    Ключ берётся при каждом запросе — его смена в настройках действует сразу.

    Args:
        api_key: Функция, возвращающая ключ API (обычно из ``SecretStore``).
        base_url: Базовый адрес API.
        concurrency: Сколько запросов выполнять одновременно.
        max_attempts: Сколько всего попыток (первая + повторы).
        http_client: Готовый клиент ``httpx2`` (в тестах — с ``MockTransport``).
        sleep: Функция ожидания между попытками (в тестах — без реальной паузы).
    """

    def __init__(
        self,
        api_key: ApiKeyProvider,
        *,
        base_url: str = JSONSEO_BASE_URL,
        concurrency: int = JSONSEO_DEFAULT_CONCURRENCY,
        max_attempts: int = JSONSEO_MAX_ATTEMPTS,
        http_client: httpx2.AsyncClient | None = None,
        sleep: SleepFunc = asyncio.sleep,
    ) -> None:
        """Создаёт транспорт."""
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._semaphore = asyncio.Semaphore(concurrency)
        self._max_attempts = max_attempts
        self._sleep = sleep
        self._owns_client = http_client is None
        self._client = http_client or httpx2.AsyncClient(headers={"User-Agent": _USER_AGENT})

    async def __aenter__(self) -> Self:
        """Возвращает транспорт для ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Закрывает HTTP-клиент при выходе из ``async with``."""
        await self.aclose()

    async def aclose(self) -> None:
        """Закрывает HTTP-клиент, если транспорт создавал его сам."""
        if self._owns_client:
            await self._client.aclose()

    async def request(
        self,
        path: str,
        params: Mapping[str, ParamValue],
        *,
        read_timeout: float = JSONSEO_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        """Выполняет метод API и возвращает JSON-ответ.

        Args:
            path: Путь метода, например ``/yandex`` или ``/balance``.
            params: Параметры метода.
            read_timeout: Таймаут чтения ответа, секунды (для ``ai=1`` — 300).

        Returns:
            Разобранный JSON-объект ответа.

        Raises:
            SecretNotSetError: Ключ API не задан.
            JsonSeoError: Ошибка API (подклассы — по коду ответа).
        """
        form = encode_params(params)
        retrying = AsyncRetrying(
            stop=stop_after_attempt(self._max_attempts),
            wait=self._wait_seconds,
            retry=retry_if_exception_type(_RetryableError),
            sleep=self._sleep,
            before_sleep=self._log_retry,
            reraise=True,
        )
        try:
            async for attempt in retrying:
                with attempt:
                    return await self._send_once(path, form, read_timeout)
        except _RetryableError as exc:
            raise exc.final from exc
        msg = "Повторы завершились без результата"  # недостижимо: reraise=True
        raise JsonSeoError(msg)

    async def _send_once(
        self, path: str, form: dict[str, str], read_timeout: float
    ) -> dict[str, Any]:
        """Одна попытка запроса (с учётом лимита параллельности)."""
        headers = {"Authorization": f"Bearer {self._api_key().get_secret_value()}"}
        url = f"{self._base_url}{path}"
        started = time.perf_counter()
        async with self._semaphore:
            try:
                response = await self._client.post(
                    url,
                    data=form,
                    headers=headers,
                    timeout=httpx2.Timeout(read_timeout, connect=JSONSEO_CONNECT_TIMEOUT_SECONDS),
                )
            except httpx2.TransportError as exc:
                logger.warning("jsonseo %s: сетевая ошибка %s", path, type(exc).__name__)
                raise _RetryableError(
                    JsonSeoUnavailableError(f"Нет связи с jsonseo: {type(exc).__name__}")
                ) from exc
        elapsed = time.perf_counter() - started
        logger.debug("jsonseo %s → %s за %.2f с", path, response.status_code, elapsed)
        if response.status_code != httpx2.codes.OK:
            raise _error_for_status(response)
        return self._parse_json(path, response)

    @staticmethod
    def _parse_json(path: str, response: httpx2.Response) -> dict[str, Any]:
        """Разбирает успешный ответ; ожидается JSON-объект."""
        try:
            body = response.json()
        except ValueError as exc:
            msg = f"jsonseo {path}: ответ не JSON"
            raise JsonSeoResponseError(msg, upstream_status=response.status_code) from exc
        if not isinstance(body, dict):
            msg = f"jsonseo {path}: ожидался JSON-объект"
            raise JsonSeoResponseError(msg, upstream_status=response.status_code)
        return body

    @staticmethod
    def _wait_seconds(state: RetryCallState) -> float:
        """Пауза перед повтором: ``Retry-After`` или экспоненциальная задержка."""
        exc = state.outcome.exception() if state.outcome else None
        if isinstance(exc, _RetryableError) and exc.retry_after is not None:
            return exc.retry_after
        delay = JSONSEO_BACKOFF_INITIAL_SECONDS * 2 ** (state.attempt_number - 1)
        return float(min(delay, JSONSEO_BACKOFF_MAX_SECONDS))

    @staticmethod
    def _log_retry(state: RetryCallState) -> None:
        """Пишет в лог о повторе запроса."""
        exc = state.outcome.exception() if state.outcome else None
        logger.warning("jsonseo: попытка %s не удалась (%s), повтор", state.attempt_number, exc)
