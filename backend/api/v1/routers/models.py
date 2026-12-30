"""Model Performance & Dataset Architecture API endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from backend.schemas.analytics import ModelPerformanceResponse
from backend.services import analytics_service as svc

router = APIRouter(prefix="/models", tags=["Model Performance"])


@router.get("/performance", response_model=ModelPerformanceResponse, summary="ML model evaluation metrics & dataset metadata")
def model_performance() -> ModelPerformanceResponse:
    return ModelPerformanceResponse(**svc.get_model_performance())
