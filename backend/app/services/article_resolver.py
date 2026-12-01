from __future__ import annotations

import re
from typing import Optional

from ..config import get_settings
from ..database import DatabaseUnavailableError, get_database
from ..models import Article
from .news_provider import article_cache

HTML_TAG_RE = re.compile(r"<[^>]+>")


def _sanitize_text(value: str) -> str:
    return re.sub(r"\s+", " ", HTML_TAG_RE.sub("", value or "")).strip()


def resolve_trusted_article(
    article_id: str,
    fallback: Optional[Article] = None,
) -> Optional[Article]:
    """
    Resolve an article preferentially from server-side cache or MongoDB records
    rather than blindly trusting client-supplied payloads.
    """
    cached = article_cache.get(article_id)
    if cached is not None:
        return cached

    user_id = get_settings().demo_user_id
    try:
        db = get_database()
        for col_name in ("bookmarks", "reading_history"):
            doc = db[col_name].find_one(
                {"userId": user_id, "articleId": article_id},
                {"_id": 0, "article": 1},
            )
            if doc and isinstance(doc.get("article"), dict):
                resolved = Article(**doc["article"])
                article_cache.put(resolved)
                return resolved
    except DatabaseUnavailableError:
        pass

    if fallback is not None and fallback.id == article_id:
        if not fallback.url.startswith(("http://", "https://")):
            return None
        sanitized = Article(
            id=fallback.id,
            title=_sanitize_text(fallback.title),
            description=_sanitize_text(fallback.description),
            content=_sanitize_text(fallback.content),
            imageUrl=(
                fallback.imageUrl
                if fallback.imageUrl and fallback.imageUrl.startswith(("http://", "https://"))
                else None
            ),
            source=_sanitize_text(fallback.source) or "Unknown Source",
            author=_sanitize_text(fallback.author) or "Staff Reporter",
            publishedAt=fallback.publishedAt,
            category=_sanitize_text(fallback.category) or "Global",
            url=fallback.url,
            hasFullContent=fallback.hasFullContent,
        )
        if not sanitized.title:
            return None
        return sanitized

    return None
