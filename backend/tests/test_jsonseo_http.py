"""Тесты HTTP-транспорта jsonseo (сеть подменяется MockTransport)."""

from collections.abc import Callable
from urllib.parse import parse_qs

import httpx2
import pytest
from pydantic import SecretStr

from app.clients.jsonseo.http import JsonSeoTransport, encode_params, parse_retry_after
from app.core.constants import JSONSEO_MAX_ATTEMPTS, JSONSEO_RETRY_AFTER_DEFAULT_SECONDS
from app.core.exceptions import (
    JsonSeoAuthError,
    JsonSeoError,
    JsonSeoInsufficientFundsError,
    JsonSeoInvalidParamsError,
    JsonSeoRateLimitError,
    JsonSeoResponseError,
    JsonSeoUnavailableError,
    SecretNotSetError,
)

Handler = Callable[[httpx2.Request], httpx2.Response]
API_KEY = "test-key-123"


class Recorder:
    """Отдаёт заранее заданные ответы по очереди и запоминает запросы."""

    def __init__(self, *responses: httpx2.Response | Exception) -> None:
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class SleepRecorder:
    """Вместо реальной паузы запоминает её длительность."""

    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)


def make_transport(handler: Handler, sleep: SleepRecorder | None = None) -> JsonSeoTransport:
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    return JsonSeoTransport(
        lambda: SecretStr(API_KEY),
        base_url="https://jsonseo.test/api",
        http_client=client,
        sleep=sleep or SleepRecorder(),
    )


def form_of(request: httpx2.Request) -> dict[str, list[str]]:
    return parse_qs(request.content.decode())


# --- Вспомогательные функции ---


def test_encode_params() -> None:
    assert encode_params({"text": "ноутбук", "pages": 2, "ai": True, "ads": False, "x": None}) == {
        "text": "ноутбук",
        "pages": "2",
        "ai": "1",
        "ads": "0",
    }


@pytest.mark.parametrize(
    ("value", "expected"),
    [("7", 7.0), (" 2.5 ", 2.5), (None, JSONSEO_RETRY_AFTER_DEFAULT_SECONDS), ("скоро", 5.0)],
)
def test_parse_retry_after(value: str | None, expected: float) -> None:
    assert parse_retry_after(value) == expected


# --- Успешные ответы ---


async def test_success_sends_form_with_bearer() -> None:
    recorder = Recorder(httpx2.Response(200, json={"balance": 12.5, "currency": "RUB"}))
    async with make_transport(recorder) as transport:
        body = await transport.request("/yandex", {"text": "купить ноутбук", "ai": True})

    assert body == {"balance": 12.5, "currency": "RUB"}
    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == "https://jsonseo.test/api/yandex"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert request.headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert form_of(request) == {"text": ["купить ноутбук"], "ai": ["1"]}
    assert "key" not in form_of(request)


async def test_missing_key_raises_before_request() -> None:
    recorder = Recorder()

    def no_key() -> SecretStr:
        raise SecretNotSetError("Ключ API jsonseo не задан")

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(recorder))
    transport = JsonSeoTransport(no_key, http_client=client, sleep=SleepRecorder())
    with pytest.raises(SecretNotSetError):
        await transport.request("/balance", {})
    assert recorder.requests == []


# --- Окончательные ошибки: без повторов ---


@pytest.mark.parametrize(
    ("status", "error_cls"),
    [
        (402, JsonSeoInsufficientFundsError),
        (403, JsonSeoAuthError),
        (404, JsonSeoError),
        (413, JsonSeoError),
    ],
)
async def test_final_errors_not_retried(status: int, error_cls: type[JsonSeoError]) -> None:
    recorder = Recorder(httpx2.Response(status, json={"message": "ошибка"}))
    async with make_transport(recorder) as transport:
        with pytest.raises(error_cls) as info:
            await transport.request("/yandex", {"text": "q"})
    assert info.value.upstream_status == status
    assert len(recorder.requests) == 1


async def test_invalid_params_keeps_errors() -> None:
    body = {"message": "Неверный параметр", "errors": {"pages": ["от 1 до 20"], "ai": "нельзя"}}
    recorder = Recorder(httpx2.Response(422, json=body))
    async with make_transport(recorder) as transport:
        with pytest.raises(JsonSeoInvalidParamsError) as info:
            await transport.request("/yandex", {"text": "q", "pages": 30})
    assert "Неверный параметр" in info.value.message
    assert info.value.errors == {"pages": ["от 1 до 20"], "ai": ["нельзя"]}
    assert len(recorder.requests) == 1


async def test_error_without_json_body() -> None:
    recorder = Recorder(httpx2.Response(405, text="<html>Method Not Allowed</html>"))
    async with make_transport(recorder) as transport:
        with pytest.raises(JsonSeoError, match="код 405"):
            await transport.request("/yandex", {})


# --- Повторы ---


async def test_retry_after_429_then_success() -> None:
    recorder = Recorder(
        httpx2.Response(429, headers={"Retry-After": "3"}),
        httpx2.Response(200, json={"ok": True}),
    )
    sleep = SleepRecorder()
    async with make_transport(recorder, sleep) as transport:
        assert await transport.request("/balance", {}) == {"ok": True}
    assert sleep.delays == [3.0]
    assert len(recorder.requests) == 2


async def test_429_with_too_long_retry_after_is_final() -> None:
    recorder = Recorder(httpx2.Response(429, headers={"Retry-After": "3600"}))
    async with make_transport(recorder) as transport:
        with pytest.raises(JsonSeoRateLimitError):
            await transport.request("/balance", {})
    assert len(recorder.requests) == 1


async def test_429_exhausted() -> None:
    responses = [httpx2.Response(429, headers={"Retry-After": "1"})] * JSONSEO_MAX_ATTEMPTS
    recorder = Recorder(*responses)
    async with make_transport(recorder) as transport:
        with pytest.raises(JsonSeoRateLimitError):
            await transport.request("/balance", {})
    assert len(recorder.requests) == JSONSEO_MAX_ATTEMPTS


async def test_503_exponential_backoff_then_unavailable() -> None:
    responses = [httpx2.Response(503, json={"message": "нет выдачи"})] * JSONSEO_MAX_ATTEMPTS
    recorder = Recorder(*responses)
    sleep = SleepRecorder()
    async with make_transport(recorder, sleep) as transport:
        with pytest.raises(JsonSeoUnavailableError, match="нет выдачи") as info:
            await transport.request("/yandex", {"text": "q"})
    assert info.value.upstream_status == 503
    assert sleep.delays == [1.0, 2.0, 4.0]


async def test_network_error_retried() -> None:
    recorder = Recorder(
        httpx2.ConnectError("нет сети"),
        httpx2.ReadTimeout("долго"),
        httpx2.Response(200, json={"ok": True}),
    )
    async with make_transport(recorder) as transport:
        assert await transport.request("/yandex", {"text": "q"}) == {"ok": True}
    assert len(recorder.requests) == 3


async def test_502_non_json_retried() -> None:
    recorder = Recorder(
        httpx2.Response(502, text="Bad Gateway"),
        httpx2.Response(200, json={"ok": True}),
    )
    async with make_transport(recorder) as transport:
        assert await transport.request("/yandex", {"text": "q"}) == {"ok": True}


# --- Неожиданный формат успешного ответа ---


@pytest.mark.parametrize("content", [b"not json", b"[1, 2]"])
async def test_bad_success_body(content: bytes) -> None:
    recorder = Recorder(httpx2.Response(200, content=content))
    async with make_transport(recorder) as transport:
        with pytest.raises(JsonSeoResponseError):
            await transport.request("/yandex", {"text": "q"})


async def test_key_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    recorder = Recorder(httpx2.Response(503), httpx2.Response(200, json={}))
    async with make_transport(recorder) as transport:
        await transport.request("/yandex", {"text": "q"})
    assert API_KEY not in caplog.text
