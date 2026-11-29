"""Методы API jsonseo.ru: выдача, регионы, подсказки, Вордстат, баланс.

Здесь только перевод «параметры → запрос → схема ответа». Стоимость,
бизнес-правила и выбор параметров из профилей — в сервисах.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.clients.jsonseo.http import JsonSeoRequester, ParamValue
from app.clients.jsonseo.schemas import (
    BalanceResponse,
    FrequencyResponse,
    GoogleRegionsResponse,
    GraphResponse,
    GraphType,
    SearchResponse,
    SuggestResponse,
    WordstatDevice,
    WordstatKind,
    WordstatResponse,
    YandexRegionsResponse,
)
from app.clients.search_engine import Device
from app.core.constants import (
    JSONSEO_AI_TIMEOUT_SECONDS,
    JSONSEO_MAX_PAGES,
    JSONSEO_MIN_PAGES,
    JSONSEO_TIMEOUT_SECONDS,
)
from app.core.exceptions import JsonSeoResponseError

# Соответствие устройства выдачи устройству Вордстата.
WORDSTAT_DEVICE_BY_DEVICE: dict[Device, WordstatDevice] = {
    Device.DESKTOP: WordstatDevice.DESKTOP,
    Device.MOBILE: WordstatDevice.PHONE,
    Device.TABLET: WordstatDevice.TABLET,
}


class SearchParams(BaseModel):
    """Общие параметры выдачи Яндекса и Google.

    ``device`` обязателен: по умолчанию jsonseo отдаёт мобильную выдачу,
    поэтому устройство всегда передаётся явно.
    """

    model_config = ConfigDict(frozen=True)

    text: str = Field(min_length=1)
    device: Device
    pages: int = Field(default=JSONSEO_MIN_PAGES, ge=JSONSEO_MIN_PAGES, le=JSONSEO_MAX_PAGES)
    ai: bool = False
    ads: bool = False
    all_cards: bool = True  # all=1: колдунщики и фактическая позиция, бесплатно
    break_domain: str | None = None
    zone: str | None = None

    def common_params(self) -> dict[str, ParamValue]:
        """Параметры, одинаковые для обеих ПС."""
        return {
            "text": self.text,
            "device": self.device.value,
            "pages": self.pages,
            "ai": self.ai,
            "ads": self.ads,
            "all": self.all_cards,
            "break_domain": self.break_domain,
            "zone": self.zone,
        }


class YandexSearchParams(SearchParams):
    """Параметры /yandex."""

    region: int  # lr


class GoogleSearchParams(SearchParams):
    """Параметры /google. Регион — ``region`` (ID Google) или ``uule``."""

    region: int | None = None
    uule: str | None = None
    gl: str | None = None
    hl: str | None = None

    @model_validator(mode="after")
    def _check_device(self) -> "GoogleSearchParams":
        """Google не поддерживает планшеты."""
        if self.device is Device.TABLET:
            msg = "Google не поддерживает устройство «планшет»"
            raise ValueError(msg)
        return self


def _parse[ModelT: BaseModel](model: type[ModelT], body: dict[str, Any], path: str) -> ModelT:
    """Проверяет ответ по схеме; несовпадение — ``JsonSeoResponseError``."""
    try:
        return model.model_validate(body)
    except ValidationError as exc:
        msg = f"jsonseo {path}: неожиданный формат ответа ({exc.error_count()} ошибок)"
        raise JsonSeoResponseError(msg) from exc


def _wordstat_params(
    text: str,
    kind: WordstatKind,
    regions: list[int] | None,
    devices: list[WordstatDevice] | None,
) -> dict[str, ParamValue]:
    """Параметры методов Вордстата: регионы и устройства — через запятую."""
    return {
        "text": text,
        "kind": kind.value,
        "region": ",".join(str(region) for region in regions) if regions else None,
        "device": ",".join(device.value for device in devices) if devices else None,
    }


class JsonSeoClient:
    """Клиент API jsonseo.ru.

    Args:
        transport: HTTP-транспорт (авторизация, повторы, ошибки) или подмена в тестах.
    """

    def __init__(self, transport: JsonSeoRequester) -> None:
        """Создаёт клиент поверх транспорта."""
        self._transport = transport

    async def balance(self) -> BalanceResponse:
        """Баланс (бесплатно, 30 запросов в минуту)."""
        body = await self._transport.request("/balance", {})
        return _parse(BalanceResponse, body, "/balance")

    async def yandex_search(self, params: YandexSearchParams) -> SearchResponse:
        """Выдача Яндекса: 0,01 ₽ × страницы (+ ИИ-ответ и реклама, если включены)."""
        query = params.common_params() | {"region": params.region}
        return await self._search("/yandex", query, ai=params.ai)

    async def google_search(self, params: GoogleSearchParams) -> SearchResponse:
        """Выдача Google: 0,01 ₽ × страницы (+ ИИ-ответ и реклама, если включены)."""
        query = params.common_params() | {
            "region": params.region,
            "uule": params.uule,
            "gl": params.gl,
            "hl": params.hl,
        }
        return await self._search("/google", query, ai=params.ai)

    async def _search(self, path: str, query: dict[str, ParamValue], *, ai: bool) -> SearchResponse:
        """Запрос выдачи; с ИИ-ответом — увеличенный таймаут."""
        read_timeout = JSONSEO_AI_TIMEOUT_SECONDS if ai else JSONSEO_TIMEOUT_SECONDS
        body = await self._transport.request(path, query, read_timeout=read_timeout)
        return _parse(SearchResponse, body, path)

    async def yandex_regions(self, name: str, lang: str = "ru") -> YandexRegionsResponse:
        """Поиск региона Яндекса по названию или ID (бесплатно, до 30 результатов)."""
        body = await self._transport.request("/yandex/regions", {"name": name, "lang": lang})
        return _parse(YandexRegionsResponse, body, "/yandex/regions")

    async def google_regions(self, name: str, lang: str = "ru") -> GoogleRegionsResponse:
        """Поиск региона Google по названию (бесплатно, до 30 результатов)."""
        body = await self._transport.request("/google/regions", {"name": name, "lang": lang})
        if "regions" not in body and isinstance(body.get("results"), list):
            body = {"regions": body["results"]}  # формат списка в документации не уточнён
        return _parse(GoogleRegionsResponse, body, "/google/regions")

    async def yandex_suggest(
        self, text: str, region: int, zone: str | None = None
    ) -> SuggestResponse:
        """Подсказки Яндекса: до 50, 0,01 ₽ за запрос."""
        params: dict[str, ParamValue] = {"text": text, "region": region, "zone": zone}
        body = await self._transport.request("/yandex/suggest", params)
        return _parse(SuggestResponse, body, "/yandex/suggest")

    async def google_suggest(
        self,
        text: str,
        region: int | None = None,
        gl: str | None = None,
        hl: str | None = None,
    ) -> SuggestResponse:
        """Подсказки Google: до ~15, 0,01 ₽ за запрос."""
        params: dict[str, ParamValue] = {"text": text, "region": region, "gl": gl, "hl": hl}
        body = await self._transport.request("/google/suggest", params)
        return _parse(SuggestResponse, body, "/google/suggest")

    async def wordstat(
        self,
        text: str,
        kind: WordstatKind = WordstatKind.BASE,
        regions: list[int] | None = None,
        devices: list[WordstatDevice] | None = None,
    ) -> WordstatResponse:
        """Популярные и похожие запросы Вордстата, 0,01 ₽.

        Без ``regions`` — все регионы, без ``devices`` — все устройства.
        """
        params = _wordstat_params(text, kind, regions, devices)
        body = await self._transport.request("/wordstat", params)
        return _parse(WordstatResponse, body, "/wordstat")

    async def frequency(
        self,
        text: str,
        kind: WordstatKind = WordstatKind.BASE,
        regions: list[int] | None = None,
        devices: list[WordstatDevice] | None = None,
    ) -> FrequencyResponse:
        """Частотность фразы (``totalValue``), 0,01 ₽.

        Ошибка в операторах приходит с кодом 200 и полем ``error`` (запрос оплачен,
        повторять не нужно).
        """
        params = _wordstat_params(text, kind, regions, devices)
        body = await self._transport.request("/wordstat/frequency", params)
        return _parse(FrequencyResponse, body, "/wordstat/frequency")

    async def graph(
        self,
        text: str,
        kind: WordstatKind = WordstatKind.BASE,
        regions: list[int] | None = None,
        devices: list[WordstatDevice] | None = None,
        graph_type: GraphType = GraphType.MONTH,
    ) -> GraphResponse:
        """Динамика спроса (сезонность), 0,01 ₽."""
        params = _wordstat_params(text, kind, regions, devices) | {"graph_type": graph_type.value}
        body = await self._transport.request("/wordstat/graph", params)
        return _parse(GraphResponse, body, "/wordstat/graph")
