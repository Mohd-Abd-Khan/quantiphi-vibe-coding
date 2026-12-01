from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import mongomock
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database import DatabaseUnavailableError, set_database_override  # noqa: E402
from app.main import app  # noqa: E402
from app.services.news_provider import article_cache, clear_feed_cache  # noqa: E402

SAMPLE_GNEWS_PAYLOAD = {
    "totalArticles": 25,
    "articles": [
        {
            "title": "AI Chips Reach 40% Efficiency Gain in New Server Benchmarks",
            "description": "Engineers unveiled next-generation accelerators designed to reduce data center energy consumption by 40%.",
            "content": (
                "Engineers unveiled next-generation accelerators designed to reduce data center energy consumption by 40%. "
                "The new architecture pairs high-bandwidth memory with dynamic voltage scaling across 128 compute cores. "
                "Cloud providers plan pilot deployments in early 2027 to curb rising electricity demand. [+1420 chars]"
            ),
            "url": "https://example.com/ai-chips-efficiency",
            "image": "https://example.com/images/chips.jpg",
            "publishedAt": "2026-12-01T10:30:00Z",
            "source": {"name": "TechLedger", "url": "https://example.com"},
        },
        {
            "title": "AI Chips Reach 40% Efficiency Gain in New Server Benchmarks",
            "description": "Duplicate headline that should be deduplicated.",
            "content": "Duplicate content.",
            "url": "https://example.com/ai-chips-efficiency-duplicate",
            "image": "invalid-url",
            "publishedAt": "not-a-timestamp",
            "source": {"name": "MirrorDaily"},
        },
        {
            "title": "Open-Source Maintainers Adopt Automated Dependency Auditing",
            "description": "",
            "content": "",
            "url": "https://example.com/oss-auditing",
            "image": None,
            "publishedAt": "invalid-date",
            "source": {"name": "DevChronicle"},
        },
    ],
}

SAMPLE_NEWSAPI_PAYLOAD = {
    "status": "ok",
    "totalResults": 12,
    "articles": [
        {
            "source": {"id": None, "name": "MarketPulse"},
            "author": "Jane Doe",
            "title": "Central Banks Signal Steady Policy Amid Cooling Inflation",
            "description": "Policymakers noted easing price pressures across major economies.",
            "url": "https://example.com/central-banks-steady",
            "urlToImage": "https://example.com/images/markets.png",
            "publishedAt": "2026-12-01T08:00:00Z",
            "content": "Policymakers noted easing price pressures across major economies. Bond yields stabilized after the announcement. [+800 chars]",
        },
        {
            "source": {"id": None, "name": "Removed"},
            "author": None,
            "title": "[Removed]",
            "description": "[Removed]",
            "url": "https://removed.com",
            "urlToImage": None,
            "publishedAt": "2026-12-01T07:00:00Z",
            "content": None,
        },
    ],
}


class FakeHttpResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict:
        return self._payload


@pytest.fixture(autouse=True)
def reset_env_and_db():
    get_settings.cache_clear()
    article_cache._store.clear()
    clear_feed_cache()
    mock_client = mongomock.MongoClient()
    set_database_override(mock_client["test_news_aggregator"])
    os.environ["NEWS_PROVIDER"] = "auto"
    os.environ["GNEWS_API_KEY"] = "test-gnews-key"
    os.environ["NEWS_API_KEY"] = ""
    get_settings.cache_clear()
    yield
    set_database_override(None)
    get_settings.cache_clear()


client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "connected"
    assert body["newsProvider"]["provider"] == "gnews"


def test_get_news_normalizes_and_deduplicates_gnews():
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = FakeHttpResponse(200, SAMPLE_GNEWS_PAYLOAD)
        resp = client.get("/api/news?category=Tech&page=1&limit=10")

    assert resp.status_code == 200
    data = resp.json()
    assert data["category"] == "Tech"
    assert data["provider"] == "gnews"
    assert data["hasMore"] is True
    # Duplicate headline filtered out -> 2 unique articles
    assert len(data["articles"]) == 2
    first = data["articles"][0]
    assert first["source"] == "TechLedger"
    assert first["hasFullContent"] is False
    assert "[+1420 chars]" not in first["content"]

    second = data["articles"][1]
    assert second["imageUrl"] is None
    assert second["publishedAt"].endswith("Z")


def test_get_news_supports_newsapi_and_removes_placeholder():
    os.environ["NEWS_PROVIDER"] = "newsapi"
    os.environ["NEWS_API_KEY"] = "test-newsapi-key"
    get_settings.cache_clear()

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = FakeHttpResponse(200, SAMPLE_NEWSAPI_PAYLOAD)
        resp = client.get("/api/news?category=Finance&page=1&limit=10")

    assert resp.status_code == 200
    data = resp.json()
    assert data["provider"] == "newsapi"
    assert len(data["articles"]) == 1
    assert data["articles"][0]["author"] == "Jane Doe"


def test_get_news_invalid_category_returns_400():
    resp = client.get("/api/news?category=UnknownTopic")
    assert resp.status_code == 400


def test_get_news_missing_key_returns_503():
    os.environ["GNEWS_API_KEY"] = ""
    os.environ["NEWS_API_KEY"] = ""
    get_settings.cache_clear()
    resp = client.get("/api/news?category=Tech")
    assert resp.status_code == 503


def test_get_news_upstream_failure_returns_502():
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = FakeHttpResponse(429, {"errors": ["rate limit"]})
        resp = client.get("/api/news?category=Tech")
    assert resp.status_code == 502


def test_summarize_returns_exactly_three_bullets():
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = FakeHttpResponse(200, SAMPLE_GNEWS_PAYLOAD)
        news_resp = client.get("/api/news?category=Tech")

    articles = news_resp.json()["articles"]
    for art in articles:
        sum_resp = client.post(f"/api/news/{art['id']}/summarize", json={})
        assert sum_resp.status_code == 200
        body = sum_resp.json()
        assert len(body["bullets"]) == 3
        assert all(isinstance(b, str) and len(b.strip()) > 0 for b in body["bullets"])
        assert body["mode"] == "simulated-ai"


def test_bookmarks_and_history_persistence_and_deduplication():
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = FakeHttpResponse(200, SAMPLE_GNEWS_PAYLOAD)
        news_resp = client.get("/api/news?category=Tech")

    article = news_resp.json()["articles"][0]
    art_id = article["id"]

    # Bookmark add + duplicate prevention
    b1 = client.post("/api/bookmarks", json={"articleId": art_id})
    assert b1.status_code == 200
    assert b1.json()["alreadyExists"] is False

    b2 = client.post("/api/bookmarks", json={"articleId": art_id})
    assert b2.status_code == 200
    assert b2.json()["alreadyExists"] is True

    blist = client.get("/api/bookmarks").json()
    assert blist["count"] == 1
    assert blist["bookmarks"][0]["articleId"] == art_id

    # History upsert + list
    h1 = client.post("/api/history", json={"articleId": art_id})
    assert h1.status_code == 200
    h2 = client.post("/api/history", json={"articleId": art_id})
    assert h2.status_code == 200
    hlist = client.get("/api/history").json()
    assert hlist["count"] == 1

    # Delete bookmark
    bdel = client.delete(f"/api/bookmarks/{art_id}")
    assert bdel.status_code == 200
    assert client.get("/api/bookmarks").json()["count"] == 0


def test_database_unavailable_handled_gracefully():
    with patch("app.routers.user_data.get_database", side_effect=DatabaseUnavailableError("DB down")):
        resp = client.get("/api/bookmarks")
    assert resp.status_code == 503
    assert "detail" in resp.json()


def test_article_chatbot_and_conversational_discovery():
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = FakeHttpResponse(200, SAMPLE_GNEWS_PAYLOAD)
        news_resp = client.get("/api/news?category=Tech")
        article_id = news_resp.json()["articles"][0]["id"]

        # Feature 1: Ask This Article
        chat_resp = client.post(
            "/api/chat/article",
            json={
                "articleId": article_id,
                "question": "What is the main point of this article?",
            },
        )
        assert chat_resp.status_code == 200
        chat_data = chat_resp.json()
        assert chat_data["mode"] == "simulated-context-qa"
        assert "AI Chips Reach 40%" in chat_data["answer"]

        simple_resp = client.post(
            "/api/chat/article",
            json={
                "articleId": article_id,
                "question": "Explain this article in simple language.",
            },
        )
        assert simple_resp.status_code == 200
        assert "plain terms" in simple_resp.json()["answer"].lower()

        # Feature 2: Conversational News Discovery
        disc_resp = client.post(
            "/api/chat/discover",
            json={"query": "Find recent artificial intelligence news"},
        )
        assert disc_resp.status_code == 200
        disc_data = disc_resp.json()
        assert disc_data["interpretedCategory"] == "Tech"
        assert "artificial" in disc_data["extractedKeywords"]
        assert len(disc_data["articles"]) >= 1


def test_get_article_detail_and_chat_edge_cases():
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = FakeHttpResponse(200, SAMPLE_GNEWS_PAYLOAD)
        news_resp = client.get("/api/news?category=Tech")
        article_id = news_resp.json()["articles"][0]["id"]

    detail_resp = client.get(f"/api/news/{article_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == article_id

    missing_resp = client.get("/api/news/nonexistent-id-123")
    assert missing_resp.status_code == 404

    findings_resp = client.post(
        "/api/chat/article",
        json={"articleId": article_id, "question": "What are the important findings?"},
    )
    assert findings_resp.status_code == 200
    assert "40%" in findings_resp.json()["answer"]

    implications_resp = client.post(
        "/api/chat/article",
        json={"articleId": article_id, "question": "What are the possible implications?"},
    )
    assert implications_resp.status_code == 200
    assert "Tech" in implications_resp.json()["answer"]

    del_missing = client.delete("/api/bookmarks/nonexistent-id-123")
    assert del_missing.status_code == 404

