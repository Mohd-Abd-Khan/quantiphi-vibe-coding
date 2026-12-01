from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..models import (
    Article,
    PaginatedNewsResponse,
    SummarizeRequest,
    SummarizeResponse,
)
from ..services.article_resolver import resolve_trusted_article
from ..services.news_provider import (
    ProviderConfigError,
    ProviderUpstreamError,
    article_cache,
    fetch_news_by_category,
    normalize_category,
)
from ..services.summarizer import generate_three_bullet_summary

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("", response_model=PaginatedNewsResponse)
async def get_news(
    category: str = Query(default="Tech"),
    page: int = Query(default=1, ge=1, le=50),
    limit: int = Query(default=10, ge=1, le=20),
) -> PaginatedNewsResponse:
    try:
        normalized_cat = normalize_category(category)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        articles, total, provider = await fetch_news_by_category(normalized_cat, page, limit)
    except ProviderConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProviderUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    has_more = (page * limit) < total and len(articles) > 0
    return PaginatedNewsResponse(
        articles=articles,
        page=page,
        limit=limit,
        totalResults=total,
        hasMore=has_more,
        category=normalized_cat,
        provider=provider,
    )


@router.get("/{article_id}", response_model=Article)
async def get_article_detail(article_id: str) -> Article:
    article = resolve_trusted_article(article_id)
    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Article not found in active feed cache or saved records.",
        )
    return article


@router.post("/{article_id}/summarize", response_model=SummarizeResponse)
async def summarize_article(
    article_id: str,
    payload: SummarizeRequest | None = None,
) -> SummarizeResponse:
    article = resolve_trusted_article(article_id)

    if article is None and payload and (payload.title or payload.content or payload.description):
        article = Article(
            id=article_id,
            title=(payload.title or "News Article").strip(),
            description=(payload.description or "").strip(),
            content=(payload.content or payload.description or "").strip(),
            source="Publisher",
            author="Staff",
            publishedAt="2026-01-01T00:00:00Z",
            category="Global",
            url="https://example.com",
            hasFullContent=False,
        )

    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Article text unavailable for summarization.",
        )

    # Ensure cached articles still keep full text if passed or cached
    article_cache.put(article)
    bullets = generate_three_bullet_summary(article)
    return SummarizeResponse(articleId=article_id, bullets=bullets)
