"""
ai/state.py
-----------
Shared LangGraph state definition for the multi-agent analytics workflow.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    question: str
    history: List[Dict[str, str]]  # [{"role": "user"|"assistant", "content": "..."}]
    domain: str  # "greeting" | "ambiguous" | "out_of_scope" | "sql" | "ml" | "hybrid" | "blocked"
    intent: str  # detailed intent classification label
    needs_sql: bool
    needs_ml: bool
    ml_topic: Optional[str]  # "segmentation" | "forecast" | "recommendations" | "all"
    sql_query: Optional[str]
    sql_result: Optional[List[Dict[str, Any]]]
    sql_columns: Optional[List[str]]
    sql_error: Optional[str]
    ml_result: Optional[Dict[str, Any]]
    insights: Optional[str]
    chart_spec: Optional[Dict[str, Any]]
    verified: bool
    verification_notes: List[str]
    answer: str
    data_sources: List[str]
    workflow_steps: List[str]
    retry_count: int
    llm_mode: str
    llm_calls: int
