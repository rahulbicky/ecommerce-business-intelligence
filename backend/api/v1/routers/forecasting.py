"""Revenue Forecasting API endpoints."""

from __future__ import annotations

from typing import List, Literal

from fastapi import APIRouter, Query

from backend.schemas.analytics import ForecastMetricItem, ForecastSeriesResponse
from backend.services import analytics_service as svc

router = APIRouter(prefix="/forecasting", tags=["Revenue Forecasting"])


@router.get("/series", response_model=ForecastSeriesResponse, summary="30-day or 90-day revenue forecasts")
def forecast_series(
    horizon: Literal["30d", "90d"] = Query(default="30d"),
    granularity: Literal["daily", "weekly"] = Query(default="daily"),
) -> ForecastSeriesResponse:
    return ForecastSeriesResponse(**svc.get_forecast_series(horizon=horizon, granularity=granularity))


@router.get("/metrics", response_model=List[ForecastMetricItem], summary="Chronological forecast evaluation metrics")
def forecast_metrics() -> List[ForecastMetricItem]:
    return [ForecastMetricItem(**r) for r in svc.get_forecast_metrics()]
