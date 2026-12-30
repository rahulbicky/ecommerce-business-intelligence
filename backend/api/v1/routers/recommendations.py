"""Product Recommendations API endpoints."""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Query

from backend.schemas.analytics import RecommendationsResponse
from backend.services import analytics_service as svc

router = APIRouter(tags=["Product Intelligence"])


@router.get("/recommendations", response_model=RecommendationsResponse, summary="FP-Growth association recommendations")
def recommendations(
    level: Literal["category", "product"] = Query(default="category"),
    source_item: Optional[str] = Query(default=None, min_length=1, max_length=128),
    limit: int = Query(default=10, ge=1, le=50),
) -> RecommendationsResponse:
    return RecommendationsResponse(**svc.get_recommendations(level=level, source_item=source_item, limit=limit))
