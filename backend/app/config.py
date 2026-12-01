from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    """Application settings loaded from environment variables."""

    def __init__(self) -> None:
        self.news_provider: str = os.getenv("NEWS_PROVIDER", "auto").strip().lower()
        self.gnews_api_key: str = os.getenv("GNEWS_API_KEY", "").strip()
        self.news_api_key: str = os.getenv("NEWS_API_KEY", "").strip()
        self.mongodb_uri: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017").strip()
        self.mongodb_db_name: str = os.getenv("MONGODB_DB_NAME", "news_aggregator").strip()
        self.demo_user_id: str = os.getenv("DEMO_USER_ID", "demo-user-01").strip()
        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
        self.cors_origins: list[str] = [
            origin.strip() for origin in raw_origins.split(",") if origin.strip()
        ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
