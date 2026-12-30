"""
backend/main.py
---------------
FastAPI application entrypoint for the E-Commerce Intelligence Platform.
Run locally:
    uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
"""

from __future__ import annotations

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from backend.api.v1.routers import (
    ai,
    customers,
    executive,
    forecasting,
    health,
    models,
    recommendations,
    sellers,
)
from backend.core.config import get_settings
from backend.core.exceptions import register_exception_handlers
from backend.core.security import RequestSizeLimitMiddleware


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "High-performance read-only analytics API backed by MySQL materialized "
            "warehouse tables, precomputed ML insights, and LangGraph Text-to-SQL."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(RequestSizeLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    register_exception_handlers(app)

    prefix = settings.API_V1_PREFIX
    app.include_router(health.router, prefix=prefix)
    app.include_router(executive.router, prefix=prefix)
    app.include_router(customers.router, prefix=prefix)
    app.include_router(forecasting.router, prefix=prefix)
    app.include_router(recommendations.router, prefix=prefix)
    app.include_router(sellers.router, prefix=prefix)
    app.include_router(ai.router, prefix=prefix)
    app.include_router(models.router, prefix=prefix)

    @app.get("/health", include_in_schema=False)
    def root_health_redirect() -> RedirectResponse:
        return RedirectResponse(url=f"{prefix}/health", status_code=307)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect width="64" height="64" rx="14" fill="#0F172A"/>'
            '<rect x="14" y="34" width="8" height="16" rx="2" fill="#38BDF8"/>'
            '<rect x="28" y="24" width="8" height="26" rx="2" fill="#FF7900"/>'
            '<rect x="42" y="14" width="8" height="36" rx="2" fill="#22C55E"/>'
            "</svg>"
        )
        return Response(content=svg, media_type="image/svg+xml")

    return app


app = create_app()
