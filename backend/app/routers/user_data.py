from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Query
from pymongo.errors import PyMongoError

from ..config import get_settings
from ..database import DatabaseUnavailableError, get_database
from ..models import ArticleReferenceRequest, HistoryRecord, SavedArticleRecord
from ..services.article_resolver import resolve_trusted_article

router = APIRouter(prefix="/api", tags=["persistence"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@router.get("/bookmarks")
def list_bookmarks(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, object]:
    user_id = get_settings().demo_user_id
    try:
        db = get_database()
        cursor = (
            db["bookmarks"]
            .find({"userId": user_id}, {"_id": 0})
            .sort("savedAt", -1)
            .limit(limit)
        )
        items = [SavedArticleRecord(**doc).model_dump() for doc in cursor]
        return {"bookmarks": items, "count": len(items), "userId": user_id}
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=500, detail="Failed to retrieve bookmarks.") from exc


@router.post("/bookmarks")
def add_bookmark(payload: ArticleReferenceRequest) -> dict[str, object]:
    article = resolve_trusted_article(payload.articleId, payload.article)
    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Article could not be verified or found to bookmark.",
        )

    user_id = get_settings().demo_user_id
    now_iso = _now_iso()
    try:
        db = get_database()
        existing = db["bookmarks"].find_one(
            {"userId": user_id, "articleId": article.id},
            {"_id": 0},
        )
        if existing:
            return {
                "message": "Article is already bookmarked.",
                "alreadyExists": True,
                "bookmark": SavedArticleRecord(**existing).model_dump(),
            }

        record = SavedArticleRecord(
            userId=user_id,
            articleId=article.id,
            article=article,
            savedAt=now_iso,
        )
        db["bookmarks"].insert_one(record.model_dump())
        return {
            "message": "Article saved to bookmarks.",
            "alreadyExists": False,
            "bookmark": record.model_dump(),
        }
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=500, detail="Failed to save bookmark.") from exc


@router.delete("/bookmarks/{article_id}")
def remove_bookmark(article_id: str) -> dict[str, object]:
    user_id = get_settings().demo_user_id
    try:
        db = get_database()
        result = db["bookmarks"].delete_one({"userId": user_id, "articleId": article_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Bookmark not found.")
        return {"message": "Bookmark removed.", "articleId": article_id}
    except HTTPException:
        raise
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=500, detail="Failed to remove bookmark.") from exc


@router.get("/history")
def list_history(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, object]:
    user_id = get_settings().demo_user_id
    try:
        db = get_database()
        cursor = (
            db["reading_history"]
            .find({"userId": user_id}, {"_id": 0})
            .sort("viewedAt", -1)
            .limit(limit)
        )
        items = [HistoryRecord(**doc).model_dump() for doc in cursor]
        return {"history": items, "count": len(items), "userId": user_id}
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=500, detail="Failed to retrieve reading history.") from exc


@router.post("/history")
def record_history(payload: ArticleReferenceRequest) -> dict[str, object]:
    article = resolve_trusted_article(payload.articleId, payload.article)
    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Article could not be verified or found to record in history.",
        )

    user_id = get_settings().demo_user_id
    now_iso = _now_iso()
    record = HistoryRecord(
        userId=user_id,
        articleId=article.id,
        article=article,
        viewedAt=now_iso,
    )
    try:
        db = get_database()
        db["reading_history"].update_one(
            {"userId": user_id, "articleId": article.id},
            {"$set": record.model_dump()},
            upsert=True,
        )
        return {
            "message": "Added to reading history.",
            "entry": record.model_dump(),
        }
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=500, detail="Failed to update reading history.") from exc
