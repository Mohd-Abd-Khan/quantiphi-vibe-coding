from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .database import check_database_health
from .routers import chat, news, user_data
from .services.news_provider import ProviderConfigError, resolve_provider

settings = get_settings()

app = FastAPI(
    title="PulseWire News Aggregator API",
    version="1.0.0",
    description="REST API for personalized news aggregation, MongoDB persistence, simulated 3-bullet summarization, and conversational discovery.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred."},
    )


@app.get("/api/health")
def health_check() -> dict[str, object]:
    db_health = check_database_health()
    try:
        provider, _ = resolve_provider()
        news_status = {"status": "configured", "provider": provider}
    except ProviderConfigError as exc:
        news_status = {"status": "unconfigured", "detail": str(exc)}

    return {
        "status": "ok",
        "database": db_health,
        "newsProvider": news_status,
        "demoUserId": settings.demo_user_id,
    }


app.include_router(news.router)
app.include_router(user_data.router)
app.include_router(chat.router)
