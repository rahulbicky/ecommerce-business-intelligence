"""Seller Performance and Delivery SLA API endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Query

from backend.schemas.analytics import DeliverySLAResponse, SellerPerformanceItem
from backend.services import analytics_service as svc

router = APIRouter(tags=["Seller & Logistics"])


@router.get("/sellers/performance", response_model=List[SellerPerformanceItem], summary="Top sellers by allocated revenue")
def seller_performance(
    limit: int = Query(default=10, ge=1, le=50),
    state: Optional[str] = Query(default=None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"),
) -> List[SellerPerformanceItem]:
    return [SellerPerformanceItem(**r) for r in svc.get_seller_performance(limit=limit, state=state)]


@router.get("/delivery/sla", response_model=DeliverySLAResponse, summary="Payment breakdown and delivery SLA by state")
def delivery_sla(
    limit: int = Query(default=15, ge=1, le=27),
    state: Optional[str] = Query(default=None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"),
) -> DeliverySLAResponse:
    return DeliverySLAResponse(**svc.get_delivery_sla(limit=limit, state=state))
