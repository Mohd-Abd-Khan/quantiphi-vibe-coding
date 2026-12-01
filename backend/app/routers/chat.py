from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..models import (
    ArticleChatRequest,
    ArticleChatResponse,
    DiscoverChatRequest,
    DiscoverChatResponse,
)
from ..services.article_resolver import resolve_trusted_article
from ..services.chat_service import answer_article_question, interpret_discovery_query
from ..services.news_provider import (
    ProviderConfigError,
    ProviderUpstreamError,
    fetch_news_by_category,
    search_news_by_query,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/article", response_model=ArticleChatResponse)
async def chat_with_article(payload: ArticleChatRequest) -> ArticleChatResponse:
    article = resolve_trusted_article(payload.articleId, payload.articleContext)
    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Article context not found. Open an article from the feed or saved list first.",
        )

    answer = answer_article_question(article, payload.question)
    return ArticleChatResponse(
        articleId=article.id,
        question=payload.question,
        answer=answer,
    )


@router.post("/discover", response_model=DiscoverChatResponse)
async def discover_news(payload: DiscoverChatRequest) -> DiscoverChatResponse:
    parsed = interpret_discovery_query(payload.query)
    interpreted_cat = parsed["interpretedCategory"]
    category_label = str(parsed["categoryLabel"])
    search_query = str(parsed["searchQueryUsed"])
    use_category_headlines = bool(parsed["useCategoryHeadlines"])
    keywords = list(parsed["extractedKeywords"])  # type: ignore[arg-type]
    explanation = str(parsed["explanation"])

    try:
        if use_category_headlines and interpreted_cat:
            articles, total, provider = await fetch_news_by_category(
                str(interpreted_cat), payload.page, payload.limit
            )
        else:
            articles, total, provider = await search_news_by_query(
                search_query,
                payload.page,
                payload.limit,
                category_label=category_label,
            )
    except ProviderConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProviderUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return DiscoverChatResponse(
        query=payload.query,
        interpretedCategory=str(interpreted_cat) if interpreted_cat else None,
        extractedKeywords=keywords,
        searchQueryUsed=search_query,
        explanation=explanation,
        articles=articles,
        totalResults=total,
        provider=provider,
    )
