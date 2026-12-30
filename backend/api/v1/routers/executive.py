"""Executive Overview API endpoints."""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Query

from backend.schemas.analytics import (
    CategoryRevenueItem,
    ExecutiveKPIResponse,
    MonthlyTrendItem,
    StateRevenueItem,
)
from backend.services import analytics_service as svc

router = APIRouter(prefix="/executive", tags=["Executive Analytics"])


@router.get("/kpis", response_model=ExecutiveKPIResponse, summary="Executive KPIs")
def executive_kpis(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    state: Optional[str] = Query(default=None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"),
) -> ExecutiveKPIResponse:
    return ExecutiveKPIResponse(**svc.get_executive_kpis(start_date, end_date, state))


@router.get("/trends", response_model=List[MonthlyTrendItem], summary="Monthly revenue and order trends")
def monthly_trends(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    state: Optional[str] = Query(default=None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"),
) -> List[MonthlyTrendItem]:
    return [MonthlyTrendItem(**r) for r in svc.get_monthly_trends(start_date, end_date, state)]


@router.get("/top-categories", response_model=List[CategoryRevenueItem], summary="Top product categories by revenue")
def top_categories(
    limit: int = Query(default=10, ge=1, le=50),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    state: Optional[str] = Query(default=None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"),
) -> List[CategoryRevenueItem]:
    return [CategoryRevenueItem(**r) for r in svc.get_top_categories(limit, start_date, end_date, state)]


@router.get("/states", response_model=List[StateRevenueItem], summary="Top customer states by revenue")
def state_revenue(
    limit: int = Query(default=10, ge=1, le=27),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
) -> List[StateRevenueItem]:
    return [StateRevenueItem(**r) for r in svc.get_state_revenue(limit, start_date, end_date)]
