"""
backend/schemas/analytics.py
----------------------------
Strict Pydantic v2 schemas for all API endpoints.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class WarehouseTableStatus(BaseModel):
    table_name: str
    row_count: int
    checksum_revenue: Optional[float] = None
    duration_ms: int
    status: str
    refreshed_at: str


class HealthResponse(BaseModel):
    status: str
    database_connected: bool
    cache: Dict[str, int]
    warehouse_tables: List[WarehouseTableStatus]


class ExecutiveKPIResponse(BaseModel):
    total_orders: int
    unique_customers: int
    total_revenue: float
    aov: float
    repeat_customers: int
    repeat_purchase_rate: float
    on_time_delivery_pct: float
    avg_delivery_days: float
    filters_applied: Dict[str, Any]


class MonthlyTrendItem(BaseModel):
    year_month_str: str
    revenue: float
    orders: int


class CategoryRevenueItem(BaseModel):
    product_category: str
    revenue: float
    orders: int
    items_sold: int


class StateRevenueItem(BaseModel):
    customer_state: str
    revenue: float
    orders: int
    unique_customers: int


class RFMSegmentItem(BaseModel):
    rfm_segment: str
    customers: int
    avg_recency_days: float
    avg_frequency: float
    avg_spend: float
    total_revenue: float


class MLSegmentSummaryItem(BaseModel):
    cluster_id: int
    segment_label: str
    customer_count: int
    customer_share_pct: float
    avg_recency_days: float
    avg_frequency: float
    avg_monetary: float
    total_revenue: float
    recommendation: str


class PCAPointItem(BaseModel):
    cluster_id: int
    segment_label: str
    pca_1: float
    pca_2: float
    recency_days: int
    frequency: int
    monetary: float


class PCAResponse(BaseModel):
    total_returned: int
    limit: int
    offset: int
    points: List[PCAPointItem]


class CohortRetentionItem(BaseModel):
    cohort_month: str
    cohort_size: int
    months_since_first: int
    active_customers: int
    retention_pct: float


class ForecastPointItem(BaseModel):
    forecast_date: str
    model_name: str
    predicted_revenue: float
    lower_ci: Optional[float] = None
    upper_ci: Optional[float] = None


class CategoryForecastItem(BaseModel):
    product_category: str
    forecast_30d_revenue: float


class ForecastSeriesResponse(BaseModel):
    horizon: Literal["30d", "90d"]
    granularity: Literal["daily", "weekly"] = "daily"
    historical_notice: str
    series: List[ForecastPointItem]
    category_forecasts: List[CategoryForecastItem]


class ForecastMetricItem(BaseModel):
    model_name: str
    granularity: str
    mae: float
    rmse: float
    mape: Optional[float] = None
    wape: float
    smape: float
    is_best: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str


class RecommendationItem(BaseModel):
    rank_order: int
    recommended_item: str
    score_type: str
    support: Optional[float] = None
    confidence: Optional[float] = None
    lift: Optional[float] = None


class AssociationRuleItem(BaseModel):
    level: str
    antecedents: str
    consequents: str
    support: float
    confidence: float
    lift: float


class RecommendationsResponse(BaseModel):
    level: Literal["category", "product"]
    source_item: Optional[str] = None
    available_sources: List[str]
    recommendations: List[RecommendationItem]
    top_rules: List[AssociationRuleItem]
    methodology_note: str


class SellerPerformanceItem(BaseModel):
    seller_id: str
    seller_state: str
    orders: int
    items_sold: int
    revenue: float
    freight: float


class PaymentMethodItem(BaseModel):
    payment_type: str
    orders: int
    total_value: float
    avg_installments: float


class DeliveryStateSLAItem(BaseModel):
    customer_state: str
    delivered_orders: int
    avg_delivery_days: float
    late_delivery_pct: float


class DeliverySLAResponse(BaseModel):
    payment_methods: List[PaymentMethodItem]
    delivery_by_state: List[DeliveryStateSLAItem]


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class AIQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    history: List[ChatTurn] = Field(default_factory=list, max_length=6)

    @field_validator("question")
    @classmethod
    def strip_question(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Question must contain at least 2 non-whitespace characters.")
        return cleaned


class AIQueryResponse(BaseModel):
    question: str
    intent: str
    llm_mode: str
    answer: str
    sql_query: Optional[str] = None
    sql_result: List[Dict[str, Any]] = Field(default_factory=list)
    chart_spec: Optional[Dict[str, Any]] = None
    verified: bool
    verification_notes: List[str] = Field(default_factory=list)
    workflow_steps: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    llm_calls: int = 0


class ModelPerformanceResponse(BaseModel):
    dataset_summary: Dict[str, Any]
    segmentation_metrics: Dict[str, Any]
    forecasting_metrics: Dict[str, Any]
    market_basket_metrics: Dict[str, Any]
