"""Oracle Finance — FastAPI entrypoint.

Run (from backend/):  uvicorn app.main:app --reload --port 8000
"""

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import chat, checklist, compare, conversations, debate, documents, health, market, personas, portfolio

settings = get_settings()


def _warm_up() -> None:
    """Load the local models now, so the first question doesn't wait ~20 s for them."""
    try:
        from app.services.routing import route

        route("warm up")
    except Exception as e:       # e.g. empty index or offline: the app must still start
        logging.getLogger(__name__).warning("warm-up skipped: %s", e)


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
    description=(
        "Multi-Investor RAG Agent — grounded financial advice with citations."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers — one per checkpoint as they land:
app.include_router(health.router)
app.include_router(chat.router, prefix="/api/v1")        # Checkpoint 3
app.include_router(personas.router, prefix="/api/v1")    # Checkpoint 4
app.include_router(market.router, prefix="/api/v1")      # Checkpoint 5
app.include_router(debate.router, prefix="/api/v1")      # Checkpoint 7
app.include_router(checklist.router, prefix="/api/v1")   # Checkpoint 7
app.include_router(compare.router, prefix="/api/v1")  # Checkpoint 7
app.include_router(conversations.router, prefix="/api/v1")  # Checkpoint 7
app.include_router(documents.router, prefix="/api/v1")  # Checkpoint 7
app.include_router(portfolio.router, prefix="/api/v1")  # Checkpoint 7


@app.get("/")
async def root():
    return {"app": settings.app_name, "docs": "/docs"}
