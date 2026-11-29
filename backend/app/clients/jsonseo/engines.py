"""Реализации ``SearchEngineClient`` поверх jsonseo.ru: Яндекс и Google.

Переводят общий ``SearchRequest`` в параметры jsonseo, а ответ — в ``SerpPage``
с органической и фактической позицией каждой карточки.
"""

from app.clients.jsonseo.client import GoogleSearchParams, JsonSeoClient, YandexSearchParams
from app.clients.jsonseo.schemas import AdItem, AiAnswer, SearchResponse, SerpItem
from app.clients.search_engine import (
    AdData,
    AiAnswerData,
    AiSourceData,
    CardType,
    SearchEngine,
    SearchRequest,
    SerpCard,
    SerpPage,
)

# Поля SerpItem, которые переносятся в SerpCard явно (остальное — в extra).
_CARD_FIELDS = frozenset(
    {"url", "domain", "title", "passage", "type", "name", "subtype", "slot", "label"}
)


def _to_cards(items: list[SerpItem]) -> tuple[SerpCard, ...]:
    """Нумерует карточки: фактическая позиция — среди всех, органическая — среди органики."""
    cards: list[SerpCard] = []
    organic_position = 0
    for actual_position, item in enumerate(items, start=1):
        card_type = item.card_type
        organic: int | None = None
        if card_type is CardType.ORGANIC:
            organic_position += 1
            organic = organic_position
        # model_dump включает и неизвестные поля ответа (extra="allow").
        extra = item.model_dump(mode="json", exclude=set(_CARD_FIELDS), exclude_none=True)
        cards.append(
            SerpCard(
                actual_position=actual_position,
                organic_position=organic,
                card_type=card_type,
                url=item.url,
                domain=item.domain,
                title=item.title,
                passage=item.passage,
                name=item.name,
                subtype=item.subtype,
                slot=item.slot,
                extra=extra,
            )
        )
    return tuple(cards)


def _to_ai_answer(answer: AiAnswer | None) -> AiAnswerData | None:
    """ИИ-ответ без текста считается отсутствующим (за него не списывают)."""
    if answer is None or not answer.markdown:
        return None
    sources = tuple(
        AiSourceData(url=source.url, domain=source.domain, title=source.title)
        for source in answer.sources
    )
    follow_ups = tuple(str(item) for item in answer.follow_ups if item)
    return AiAnswerData(markdown=answer.markdown, sources=sources, follow_ups=follow_ups)


def _to_ad(item: AdItem) -> AdData:
    """Объявление в общую модель (картинки, цены, быстрые ссылки — в extra)."""
    extra = item.model_dump(
        mode="json", include={"price", "shop", "image", "sitelinks", "label"}, exclude_none=True
    )
    extra.update(item.model_extra or {})
    return AdData(
        page=item.page,
        slot=item.slot,
        domain=item.domain,
        url=item.url,
        title=item.title,
        description=item.description,
        display_url=item.display_url,
        format=item.format,
        extra=extra,
    )


def to_serp_page(
    engine: SearchEngine, request: SearchRequest, response: SearchResponse
) -> SerpPage:
    """Переводит ответ jsonseo в общую модель выдачи.

    Args:
        engine: Поисковая система.
        request: Исходный запрос.
        response: Ответ jsonseo.

    Returns:
        Выдача с пронумерованными карточками, ИИ-ответом и рекламой.
    """
    return SerpPage(
        engine=engine,
        request=request,
        cards=_to_cards(response.results),
        pages_paid=response.pages,
        exhausted=response.exhausted,
        break_domain_hit=bool(response.break_domain_hit),
        ai_answer=_to_ai_answer(response.ai_answer),
        ads=tuple(_to_ad(ad) for ad in response.ads or []),
        raw=response.model_dump(mode="json", by_alias=True, exclude_none=True),
    )


class YandexClient:
    """Выдача Яндекса через jsonseo.

    Args:
        client: Клиент jsonseo.
    """

    engine = SearchEngine.YANDEX

    def __init__(self, client: JsonSeoClient) -> None:
        """Создаёт клиент Яндекса."""
        self._client = client

    async def search(self, request: SearchRequest) -> SerpPage:
        """Получает выдачу Яндекса.

        Raises:
            ValueError: Не указан регион (для Яндекса обязателен).
            JsonSeoError: Ошибка API.
        """
        if request.region is None:
            msg = "Для Яндекса нужен регион (lr)"
            raise ValueError(msg)
        params = YandexSearchParams(
            text=request.text,
            region=request.region,
            device=request.device,
            pages=request.pages,
            ai=request.ai,
            ads=request.ads,
            break_domain=request.break_domain,
            zone=request.zone,
        )
        response = await self._client.yandex_search(params)
        return to_serp_page(self.engine, request, response)


class GoogleClient:
    """Выдача Google через jsonseo.

    Args:
        client: Клиент jsonseo.
    """

    engine = SearchEngine.GOOGLE

    def __init__(self, client: JsonSeoClient) -> None:
        """Создаёт клиент Google."""
        self._client = client

    async def search(self, request: SearchRequest) -> SerpPage:
        """Получает выдачу Google.

        Raises:
            pydantic.ValidationError: Недопустимые параметры (например, планшет).
            JsonSeoError: Ошибка API.
        """
        params = GoogleSearchParams(
            text=request.text,
            region=request.region,
            device=request.device,
            pages=request.pages,
            ai=request.ai,
            ads=request.ads,
            break_domain=request.break_domain,
            zone=request.zone,
            hl=request.language,
            gl=request.country,
            uule=request.uule,
        )
        response = await self._client.google_search(params)
        return to_serp_page(self.engine, request, response)
