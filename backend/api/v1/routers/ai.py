"""AI Business Assistant API endpoint (LangGraph + SQLGlot Text-to-SQL)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from backend.core.security import ai_rate_limiter
from backend.schemas.analytics import AIQueryRequest, AIQueryResponse
from backend.services.ai_service import run_ai_query

router = APIRouter(prefix="/ai", tags=["AI Business Assistant"])


@router.post("/query", response_model=AIQueryResponse, summary="Ask natural-language analytics question")
def query_ai_assistant(request: Request, payload: AIQueryRequest) -> AIQueryResponse:
    client_ip = request.client.host if request.client else "unknown"
    ai_rate_limiter.check(client_ip)
    return AIQueryResponse(**run_ai_query(payload))
