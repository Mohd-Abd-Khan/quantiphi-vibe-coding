from typing import Optional
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from .config import get_settings


class DatabaseUnavailableError(Exception):
    """Raised when MongoDB cannot be reached or fails an operation."""


_client: Optional[MongoClient] = None
_db_override: Optional[Database] = None
_indexes_ready: bool = False


def set_database_override(db: Optional[Database]) -> None:
    """Allows unit/integration tests to inject an isolated database instance."""
    global _db_override, _indexes_ready
    _db_override = db
    _indexes_ready = False


def get_database() -> Database:
    global _client, _indexes_ready
    if _db_override is not None:
        _ensure_indexes(_db_override)
        return _db_override

    settings = get_settings()
    try:
        if _client is None:
            _client = MongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=3000,
                connectTimeoutMS=3000,
                socketTimeoutMS=5000,
            )
        # Verify server responsiveness
        _client.admin.command("ping")
        db = _client[settings.mongodb_db_name]
        _ensure_indexes(db)
        return db
    except PyMongoError as exc:
        raise DatabaseUnavailableError(
            "Database service is currently unavailable. Please verify MongoDB is running."
        ) from exc


def _ensure_indexes(db: Database) -> None:
    global _indexes_ready
    if _indexes_ready:
        return
    try:
        db["bookmarks"].create_index(
            [("userId", ASCENDING), ("articleId", ASCENDING)],
            unique=True,
            name="uniq_user_bookmark",
        )
        db["bookmarks"].create_index(
            [("userId", ASCENDING), ("savedAt", DESCENDING)],
            name="user_bookmarks_recent",
        )
        db["reading_history"].create_index(
            [("userId", ASCENDING), ("articleId", ASCENDING)],
            unique=True,
            name="uniq_user_history",
        )
        db["reading_history"].create_index(
            [("userId", ASCENDING), ("viewedAt", DESCENDING)],
            name="user_history_recent",
        )
        _indexes_ready = True
    except PyMongoError as exc:
        raise DatabaseUnavailableError(
            "Failed to initialize database indexes."
        ) from exc


def check_database_health() -> dict[str, str]:
    try:
        get_database()
        return {"status": "connected"}
    except DatabaseUnavailableError as exc:
        return {"status": "unavailable", "detail": str(exc)}
