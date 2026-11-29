"""Тесты иерархии исключений."""

import pytest

from app.core.exceptions import (
    AppError,
    JsonSeoAuthError,
    JsonSeoError,
    JsonSeoInsufficientFundsError,
    JsonSeoInvalidParamsError,
    JsonSeoRateLimitError,
    JsonSeoResponseError,
    JsonSeoUnavailableError,
    SecretNotSetError,
)


@pytest.mark.parametrize(
    ("error_cls", "status_code"),
    [
        (JsonSeoError, 502),
        (JsonSeoInsufficientFundsError, 402),
        (JsonSeoAuthError, 400),
        (JsonSeoRateLimitError, 503),
        (JsonSeoUnavailableError, 503),
        (JsonSeoResponseError, 502),
        (SecretNotSetError, 400),
    ],
)
def test_status_codes(error_cls: type[AppError], status_code: int) -> None:
    error = error_cls("ошибка")
    assert isinstance(error, AppError)
    assert error.status_code == status_code
    assert error.message == "ошибка"


def test_jsonseo_error_keeps_upstream_status() -> None:
    error = JsonSeoUnavailableError("недоступен", upstream_status=503)
    assert error.upstream_status == 503
    assert isinstance(error, JsonSeoError)


def test_invalid_params_keeps_errors() -> None:
    error = JsonSeoInvalidParamsError("неверно", errors={"pages": ["от 1 до 20"]})
    assert error.errors == {"pages": ["от 1 до 20"]}
    assert error.upstream_status == 422
    assert error.status_code == 422


def test_invalid_params_without_errors() -> None:
    assert JsonSeoInvalidParamsError("неверно").errors == {}
