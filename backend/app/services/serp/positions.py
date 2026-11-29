"""Поиск сайта в выдаче: позиции, все URL сайта, цитирование в ИИ-ответе, реклама.

Сайт задаётся доменом, зеркалами и флагом «учитывать поддомены».
``www.`` и регистр не важны; кириллические домены сравниваются в punycode.
"""

from dataclasses import dataclass
from urllib.parse import urlsplit

from app.clients.search_engine import SerpCard, SerpPage

_WWW_PREFIX = "www."


def normalize_host(value: str) -> str:
    """Приводит домен или URL к виду для сравнения.

    Нижний регистр, без ``www.``, порта и точки в конце; кириллица → punycode.

    Args:
        value: Домен (``Example.com``) или URL (``https://www.example.com/path``).

    Returns:
        Нормализованный домен; пустая строка, если домен не найден.
    """
    raw = value.strip().lower()
    # Домен без схемы: «//» перед ним — и urlsplit отделит порт и путь.
    url = raw if "://" in raw else f"//{raw}"
    raw = (urlsplit(url).hostname or "").rstrip(".")
    raw = raw.removeprefix(_WWW_PREFIX)
    try:
        return raw.encode("idna").decode("ascii")
    except UnicodeError:
        return raw


@dataclass(frozen=True, slots=True)
class SiteMatcher:
    """Определяет, принадлежит ли домен сайту.

    Args:
        domains: Основной домен и зеркала (нормализованные).
        include_subdomains: Считать сайтом поддомены (``m.example.com``).
    """

    domains: frozenset[str]
    include_subdomains: bool = True

    @classmethod
    def create(
        cls, domain: str, mirrors: list[str] | None = None, include_subdomains: bool = True
    ) -> "SiteMatcher":
        """Создаёт проверку для домена проекта и его зеркал.

        Raises:
            ValueError: Домен пустой.
        """
        hosts = {normalize_host(item) for item in [domain, *(mirrors or [])]}
        hosts.discard("")
        if not hosts:
            msg = "Не указан домен сайта"
            raise ValueError(msg)
        return cls(frozenset(hosts), include_subdomains)

    def matches(self, domain_or_url: str | None) -> bool:
        """Принадлежит ли домен (или домен из URL) сайту."""
        if not domain_or_url:
            return False
        host = normalize_host(domain_or_url)
        if host in self.domains:
            return True
        return self.include_subdomains and any(host.endswith(f".{d}") for d in self.domains)

    def card_matches(self, card: SerpCard) -> bool:
        """Принадлежит ли карточка сайту (по домену, а если его нет — по URL)."""
        return self.matches(card.domain or card.url)


@dataclass(frozen=True, slots=True)
class SitePositions:
    """Сайт в выдаче.

    Args:
        organic_position: Лучшая органическая позиция; ``None`` — не найден.
        actual_position: Фактическая позиция той же карточки среди всех карточек.
        url: URL лучшей позиции.
        site_cards: Все органические карточки сайта (для каннибализации).
        cited_in_ai: Сайт есть в источниках ИИ-ответа.
        ai_source_urls: URL сайта среди источников ИИ-ответа.
        has_ads: Сайт показывается в рекламе.
    """

    organic_position: int | None
    actual_position: int | None
    url: str | None
    site_cards: tuple[SerpCard, ...]
    cited_in_ai: bool
    ai_source_urls: tuple[str, ...]
    has_ads: bool

    @property
    def found(self) -> bool:
        """Сайт найден в органике."""
        return self.organic_position is not None


def find_site(page: SerpPage, site: SiteMatcher) -> SitePositions:
    """Ищет сайт в выдаче.

    Args:
        page: Выдача.
        site: Проверка принадлежности домена сайту.

    Returns:
        Позиции сайта, все его URL, цитирование в ИИ-ответе и реклама.
    """
    site_cards = tuple(card for card in page.organic if site.card_matches(card))
    best = site_cards[0] if site_cards else None
    ai_urls: tuple[str, ...] = ()
    if page.ai_answer is not None:
        ai_urls = tuple(
            source.url or source.domain or ""
            for source in page.ai_answer.sources
            if site.matches(source.domain or source.url)
        )
    return SitePositions(
        organic_position=best.organic_position if best else None,
        actual_position=best.actual_position if best else None,
        url=best.url if best else None,
        site_cards=site_cards,
        cited_in_ai=bool(ai_urls),
        ai_source_urls=ai_urls,
        has_ads=any(site.matches(ad.domain or ad.url) for ad in page.ads),
    )
