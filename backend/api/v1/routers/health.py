"""Health & warehouse freshness endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from backend.schemas.analytics import HealthResponse
from backend.services.analytics_service import get_health_status

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Database & warehouse health check")
def health_check() -> HealthResponse:
    return HealthResponse(**get_health_status())
