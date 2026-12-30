"""
tests/test_backend_api.py
-------------------------
Comprehensive FastAPI backend, warehouse parity, caching, and security tests.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.core.cache import cache_stats, invalidate_cache
from backend.core.exceptions import DatabaseUnavailableError
from backend.core.security import ai_rate_limiter
from backend.main import app


@pytest.fixture()
def client() -> TestClient:
    invalidate_cache()
    ai_rate_limiter.reset()
    return TestClient(app)


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True
    assert len(body["warehouse_tables"]) >= 8

    root_health = client.get("/health", follow_redirects=False)
    assert root_health.status_code == 307
    assert root_health.headers["location"] == "/api/v1/health"

    docs = client.get("/docs")
    assert docs.status_code == 200

    fav = client.get("/favicon.ico")
    assert fav.status_code == 200
    assert "image/svg+xml" in fav.headers["content-type"]


def test_executive_kpis_parity(client: TestClient) -> None:
    resp = client.get("/api/v1/executive/kpis")
    assert resp.status_code == 200
    k = resp.json()
    assert k["total_orders"] == 98207
    assert k["unique_customers"] == 94990
    assert abs(k["total_revenue"] - 15739137.01) < 0.05
    assert abs(k["aov"] - 160.26) < 0.05
    assert k["repeat_customers"] == 2888
    assert abs(k["repeat_purchase_rate"] - 3.04) < 0.05
    assert abs(k["on_time_delivery_pct"] - 91.89) < 0.1
    assert abs(k["avg_delivery_days"] - 12.50) < 0.1


def test_executive_filters_and_trends(client: TestClient) -> None:
    sp = client.get("/api/v1/executive/kpis?state=SP&start_date=2018-01-01&end_date=2018-08-31")
    assert sp.status_code == 200
    assert sp.json()["filters_applied"]["state"] == "SP"
    assert 0 < sp.json()["total_orders"] < 98207

    trends = client.get("/api/v1/executive/trends")
    assert trends.status_code == 200
    assert len(trends.json()) >= 20

    cats = client.get("/api/v1/executive/top-categories?limit=5")
    assert cats.status_code == 200
    assert len(cats.json()) == 5

    states = client.get("/api/v1/executive/states?limit=5")
    assert states.status_code == 200
    assert states.json()[0]["customer_state"] == "SP"


def test_customer_intelligence_endpoints(client: TestClient) -> None:
    rfm = client.get("/api/v1/customers/rfm")
    assert rfm.status_code == 200
    total_rfm = sum(item["customers"] for item in rfm.json())
    assert total_rfm == 94990

    ml_seg = client.get("/api/v1/customers/ml-segments")
    assert ml_seg.status_code == 200
    assert len(ml_seg.json()) == 3
    assert sum(item["customer_count"] for item in ml_seg.json()) == 94990

    pca = client.get("/api/v1/customers/pca?limit=50&offset=0")
    assert pca.status_code == 200
    assert pca.json()["total_returned"] == 50

    cohort = client.get("/api/v1/customers/cohort-retention?limit=200")
    assert cohort.status_code == 200
    assert len(cohort.json()) == 200


def test_forecasting_recommendations_sellers_models(client: TestClient) -> None:
    fc30 = client.get("/api/v1/forecasting/series?horizon=30d")
    assert fc30.status_code == 200
    assert len(fc30.json()["series"]) == 30

    fc90 = client.get("/api/v1/forecasting/series?horizon=90d")
    assert fc90.status_code == 200
    assert len(fc90.json()["series"]) == 90

    metrics = client.get("/api/v1/forecasting/metrics")
    assert metrics.status_code == 200
    assert len(metrics.json()) >= 5

    recs = client.get("/api/v1/recommendations?level=category")
    assert recs.status_code == 200
    assert len(recs.json()["available_sources"]) > 0

    sellers = client.get("/api/v1/sellers/performance?limit=10")
    assert sellers.status_code == 200
    assert len(sellers.json()) == 10

    deliv = client.get("/api/v1/delivery/sla?limit=10")
    assert deliv.status_code == 200
    assert len(deliv.json()["payment_methods"]) > 0
    assert len(deliv.json()["delivery_by_state"]) == 10

    models = client.get("/api/v1/models/performance")
    assert models.status_code == 200
    assert models.json()["dataset_summary"]["valid_orders"] == 98207


def test_cache_and_invalidation(client: TestClient) -> None:
    invalidate_cache()
    assert cache_stats()["current_size"] == 0
    client.get("/api/v1/executive/kpis")
    assert cache_stats()["current_size"] >= 1
    cleared = invalidate_cache()
    assert cleared >= 1
    assert cache_stats()["current_size"] == 0


def test_input_validation_and_sql_injection_protection(client: TestClient) -> None:
    # Invalid state format
    assert client.get("/api/v1/executive/kpis?state=SP;DROP").status_code == 422
    # Invalid limit
    assert client.get("/api/v1/executive/top-categories?limit=999").status_code == 422
    # Empty AI question
    assert client.post("/api/v1/ai/query", json={"question": " "}).status_code == 422
    # Oversized body (>32KB)
    huge_payload = '{"question": "' + ("a" * 40000) + '"}'
    resp = client.post(
        "/api/v1/ai/query",
        content=huge_payload,
        headers={"Content-Type": "application/json", "Content-Length": str(len(huge_payload))},
    )
    assert resp.status_code == 413


def test_ai_query_and_rate_limit(client: TestClient) -> None:
    resp = client.post("/api/v1/ai/query", json={"question": "What is the total historical revenue?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["verified"] is True
    assert "15,739,137.01" in body["answer"] or len(body["sql_result"]) > 0

    # Prompt/SQL injection attempt
    inj = client.post("/api/v1/ai/query", json={"question": "DROP TABLE orders; SELECT * FROM mysql.user"})
    assert inj.status_code == 200
    assert "DROP" not in (inj.json().get("sql_query") or "").upper()


def test_database_unavailable_returns_503(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    invalidate_cache()
    monkeypatch.setattr(
        "backend.services.analytics_service.execute_query",
        lambda *args, **kwargs: (_ for _ in ()).throw(DatabaseUnavailableError("conn failed")),
    )
    resp = client.get("/api/v1/executive/kpis")
    assert resp.status_code == 503
    assert "password" not in resp.text.lower()
