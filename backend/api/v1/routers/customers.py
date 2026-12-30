"""Customer Intelligence API endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Query

from backend.schemas.analytics import (
    CohortRetentionItem,
    MLSegmentSummaryItem,
    PCAResponse,
    RFMSegmentItem,
)
from backend.services import analytics_service as svc

router = APIRouter(prefix="/customers", tags=["Customer Intelligence"])


@router.get("/rfm", response_model=List[RFMSegmentItem], summary="Traditional SQL RFM segments")
def rfm_segments() -> List[RFMSegmentItem]:
    return [RFMSegmentItem(**r) for r in svc.get_rfm_segments()]


@router.get("/ml-segments", response_model=List[MLSegmentSummaryItem], summary="ML K-Means cluster profiles")
def ml_segments() -> List[MLSegmentSummaryItem]:
    return [MLSegmentSummaryItem(**r) for r in svc.get_ml_segments()]


@router.get("/pca", response_model=PCAResponse, summary="Paginated 2D PCA cluster coordinates")
def pca_points(
    limit: int = Query(default=500, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    cluster_id: Optional[int] = Query(default=None, ge=0, le=10),
) -> PCAResponse:
    return PCAResponse(**svc.get_pca_points(limit=limit, offset=offset, cluster_id=cluster_id))


@router.get("/cohort-retention", response_model=List[CohortRetentionItem], summary="Precomputed cohort retention matrix")
def cohort_retention(
    limit: int = Query(default=300, ge=1, le=500),
) -> List[CohortRetentionItem]:
    return [CohortRetentionItem(**r) for r in svc.get_cohort_retention(limit=limit)]
