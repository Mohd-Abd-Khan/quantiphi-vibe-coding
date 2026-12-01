from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import datetime, timezone
import hashlib
import re
import time
from typing import Any, Optional
import httpx

from ..config import get_settings
from ..models import Article


class ProviderConfigError(Exception):
    """Raised when no valid news API provider key is configured."""


class ProviderUpstreamError(Exception):
    """Raised when the external news API fails or returns an invalid payload."""


CATEGORY_ALIASES: dict[str, str] = {
    "tech": "Tech",
    "technology": "Tech",
    "finance": "Finance",
    "business": "Finance",
    "global": "Global",
    "world": "Global",
    "general": "Global",
    "sports": "Sports",
    "sport": "Sports",
}

GNEWS_CATEGORY_MAP: dict[str, str] = {
    "Tech": "technology",
    "Finance": "business",
    "Global": "world",
    "Sports": "sports",
}

NEWSAPI_CATEGORY_MAP: dict[str, str] = {
    "Tech": "technology",
    "Finance": "business",
    "Global": "general",
    "Sports": "sports",
}

TRUNCATION_RE = re.compile(r"\s*\[\+?\d+\s*chars\]\s*$", re.IGNORECASE)


class ArticleCache:
    """Bounded FIFO cache for normalized articles."""

    def __init__(self, max_size: int = 1000) -> None:
        self._max_size = max_size
        self._store: OrderedDict[str, Article] = OrderedDict()

    def put(self, article: Article) -> None:
        if article.id in self._store:
            self._store.move_to_end(article.id)
        self._store[article.id] = article
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)

    def put_many(self, articles: list[Article]) -> None:
        for article in articles:
            self.put(article)

    def get(self, article_id: str) -> Optional[Article]:
        return self._store.get(article_id)


article_cache = ArticleCache()


def normalize_category(raw_category: str) -> str:
    key = raw_category.strip().lower()
    if key not in CATEGORY_ALIASES:
        raise ValueError("Invalid category. Allowed categories: Tech, Finance, Global, Sports.")
    return CATEGORY_ALIASES[key]


def _clean_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _clean_content(value: Any) -> tuple[str, bool]:
    raw = _clean_text(value)
    if not raw:
        return "", False
    was_truncated = bool(TRUNCATION_RE.search(raw))
    cleaned = TRUNCATION_RE.sub("", raw).strip()
    has_full = bool(cleaned) and not was_truncated and len(cleaned) > 260
    return cleaned, has_full


def _normalize_timestamp(value: Any) -> str:
    if isinstance(value, str) and value.strip():
        candidate = value.strip()
        if candidate.endswith("Z"):
            candidate = candidate[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            pass
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_image_url(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if cleaned.startswith("https://") or cleaned.startswith("http://"):
        return cleaned
    return None


def _build_article_id(url: str, title: str, source: str) -> str:
    seed = url.strip().lower() if url.strip() else f"{title.lower()}|{source.lower()}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def normalize_gnews_article(item: dict[str, Any], category: str) -> Optional[Article]:
    title = _clean_text(item.get("title"))
    url = _clean_text(item.get("url"))
    if not title or not url.startswith(("http://", "https://")):
        return None

    source_obj = item.get("source")
    source_name = (
        _clean_text(source_obj.get("name"))
        if isinstance(source_obj, dict)
        else _clean_text(source_obj)
    ) or "Unknown Source"
    description = _clean_text(item.get("description"))
    content, has_full = _clean_content(item.get("content"))
    if not content and description:
        content = description

    return Article(
        id=_build_article_id(url, title, source_name),
        title=title,
        description=description,
        content=content,
        imageUrl=_normalize_image_url(item.get("image")),
        source=source_name,
        author=_clean_text(item.get("author")) or source_name,
        publishedAt=_normalize_timestamp(item.get("publishedAt")),
        category=category,
        url=url,
        hasFullContent=has_full,
    )


def normalize_newsapi_article(item: dict[str, Any], category: str) -> Optional[Article]:
    title = _clean_text(item.get("title"))
    url = _clean_text(item.get("url"))
    if not title or title == "[Removed]" or not url.startswith(("http://", "https://")):
        return None

    source_obj = item.get("source")
    source_name = (
        _clean_text(source_obj.get("name"))
        if isinstance(source_obj, dict)
        else _clean_text(source_obj)
    ) or "Unknown Source"
    description = _clean_text(item.get("description"))
    content, has_full = _clean_content(item.get("content"))
    if not content and description:
        content = description

    return Article(
        id=_build_article_id(url, title, source_name),
        title=title,
        description=description,
        content=content,
        imageUrl=_normalize_image_url(item.get("urlToImage")),
        source=source_name,
        author=_clean_text(item.get("author")) or source_name,
        publishedAt=_normalize_timestamp(item.get("publishedAt")),
        category=category,
        url=url,
        hasFullContent=has_full,
    )


def _deduplicate_articles(articles: list[Article]) -> list[Article]:
    seen_ids: set[str] = set()
    seen_titles: set[str] = set()
    unique: list[Article] = []
    for art in articles:
        title_key = art.title.lower()
        if art.id in seen_ids or title_key in seen_titles:
            continue
        seen_ids.add(art.id)
        seen_titles.add(title_key)
        unique.append(art)
    return unique


def resolve_provider() -> tuple[str, str]:
    settings = get_settings()
    pref = settings.news_provider

    if pref == "gnews":
        if not settings.gnews_api_key:
            raise ProviderConfigError(
                "NEWS_PROVIDER is set to 'gnews', but GNEWS_API_KEY is not configured."
            )
        return "gnews", settings.gnews_api_key

    if pref == "newsapi":
        if not settings.news_api_key:
            raise ProviderConfigError(
                "NEWS_PROVIDER is set to 'newsapi', but NEWS_API_KEY is not configured."
            )
        return "newsapi", settings.news_api_key

    if settings.gnews_api_key:
        return "gnews", settings.gnews_api_key
    if settings.news_api_key:
        return "newsapi", settings.news_api_key

    raise ProviderConfigError(
        "No external News API key is configured. Set GNEWS_API_KEY or NEWS_API_KEY in backend/.env."
    )


_feed_cache: dict[tuple[Any, ...], tuple[float, list[Article], int]] = {}
_FEED_CACHE_TTL_SECONDS = 60.0
_gnews_lock: Optional[asyncio.Lock] = None
_last_gnews_request_ts: float = 0.0


def clear_feed_cache() -> None:
    global _last_gnews_request_ts
    _feed_cache.clear()
    _last_gnews_request_ts = 0.0


async def _fetch_gnews(
    endpoint: str, params: dict[str, Any], category_label: str
) -> tuple[list[Article], int]:
    global _gnews_lock, _last_gnews_request_ts
    cache_key = (
        "gnews",
        endpoint,
        category_label,
        tuple(sorted((k, v) for k, v in params.items() if k != "apikey")),
    )
    now = time.monotonic()
    cached = _feed_cache.get(cache_key)
    if cached and (now - cached[0]) < _FEED_CACHE_TTL_SECONDS:
        return cached[1], cached[2]

    if _gnews_lock is None:
        _gnews_lock = asyncio.Lock()

    url = f"https://gnews.io/api/v4/{endpoint}"
    async with _gnews_lock:
        # Re-check cache after acquiring lock (handles concurrent duplicate mounts)
        now = time.monotonic()
        cached = _feed_cache.get(cache_key)
        if cached and (now - cached[0]) < _FEED_CACHE_TTL_SECONDS:
            return cached[1], cached[2]

        elapsed = now - _last_gnews_request_ts
        if _last_gnews_request_ts > 0 and elapsed < 1.15:
            await asyncio.sleep(1.15 - elapsed)

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                _last_gnews_request_ts = time.monotonic()
                resp = await client.get(url, params=params)
        except httpx.HTTPError as exc:
            raise ProviderUpstreamError("Unable to reach GNews service. Please try again shortly.") from exc

    if resp.status_code in (401, 403):
        raise ProviderUpstreamError("GNews API authentication failed or quota exceeded.")
    if resp.status_code == 429:
        raise ProviderUpstreamError("GNews API rate limit reached. Please wait and retry.")
    if resp.status_code >= 400:
        raise ProviderUpstreamError(f"GNews API returned status {resp.status_code}.")

    try:
        payload = resp.json()
    except ValueError as exc:
        raise ProviderUpstreamError("GNews API returned an invalid response.") from exc

    raw_articles = payload.get("articles", [])
    if not isinstance(raw_articles, list):
        raw_articles = []

    normalized = [
        art
        for item in raw_articles
        if isinstance(item, dict)
        for art in [normalize_gnews_article(item, category_label)]
        if art is not None
    ]
    deduped = _deduplicate_articles(normalized)
    article_cache.put_many(deduped)
    total = int(payload.get("totalArticles", len(deduped)) or len(deduped))
    _feed_cache[cache_key] = (time.monotonic(), deduped, total)
    return deduped, total


async def _fetch_newsapi(
    endpoint: str, params: dict[str, Any], category_label: str
) -> tuple[list[Article], int]:
    url = f"https://newsapi.org/v2/{endpoint}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params=params)
    except httpx.HTTPError as exc:
        raise ProviderUpstreamError("Unable to reach NewsAPI service. Please try again shortly.") from exc

    if resp.status_code in (401, 403):
        raise ProviderUpstreamError("NewsAPI authentication failed. Check NEWS_API_KEY.")
    if resp.status_code == 429:
        raise ProviderUpstreamError("NewsAPI rate limit reached. Please wait and retry.")
    if resp.status_code >= 400:
        raise ProviderUpstreamError(f"NewsAPI returned status {resp.status_code}.")

    try:
        payload = resp.json()
    except ValueError as exc:
        raise ProviderUpstreamError("NewsAPI returned an invalid response.") from exc

    if payload.get("status") == "error":
        raise ProviderUpstreamError("NewsAPI reported an upstream request error.")

    raw_articles = payload.get("articles", [])
    if not isinstance(raw_articles, list):
        raw_articles = []

    normalized = [
        art
        for item in raw_articles
        if isinstance(item, dict)
        for art in [normalize_newsapi_article(item, category_label)]
        if art is not None
    ]
    deduped = _deduplicate_articles(normalized)
    article_cache.put_many(deduped)
    total = int(payload.get("totalResults", len(deduped)) or len(deduped))
    return deduped, total


async def fetch_news_by_category(
    category: str, page: int, limit: int
) -> tuple[list[Article], int, str]:
    normalized_cat = normalize_category(category)
    provider, api_key = resolve_provider()

    if provider == "gnews":
        params = {
            "category": GNEWS_CATEGORY_MAP[normalized_cat],
            "lang": "en",
            "max": limit,
            "page": page,
            "apikey": api_key,
        }
        articles, total = await _fetch_gnews("top-headlines", params, normalized_cat)
        return articles, total, "gnews"

    params = {
        "category": NEWSAPI_CATEGORY_MAP[normalized_cat],
        "language": "en",
        "pageSize": limit,
        "page": page,
        "apiKey": api_key,
    }
    articles, total = await _fetch_newsapi("top-headlines", params, normalized_cat)
    return articles, total, "newsapi"


async def search_news_by_query(
    query: str,
    page: int,
    limit: int,
    category_label: str = "Global",
) -> tuple[list[Article], int, str]:
    provider, api_key = resolve_provider()

    if provider == "gnews":
        params = {
            "q": query,
            "lang": "en",
            "max": limit,
            "page": page,
            "apikey": api_key,
        }
        articles, total = await _fetch_gnews("search", params, category_label)
        return articles, total, "gnews"

    params = {
        "q": query,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": limit,
        "page": page,
        "apiKey": api_key,
    }
    articles, total = await _fetch_newsapi("everything", params, category_label)
    return articles, total, "newsapi"
