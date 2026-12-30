"""
ai/graph.py
-----------
Compiled LangGraph multi-agent workflow with conditional routing, bounded SQL
error recovery, ML retrieval, insights, visualization, and verification.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from langgraph.graph import END, StateGraph

from ai.config import MAX_HISTORY_TURNS, MAX_SQL_RETRIES
from ai.insights_agent import run_insights_agent
from ai.llm_provider import LLMClient
from ai.ml_agent import run_ml_agent
from ai.response_generator import run_response_generator
from ai.router import route_query
from ai.sql_agent import run_sql_agent
from ai.state import AgentState
from ai.verification_agent import run_verification_agent
from ai.visualization_agent import run_visualization_agent


def build_analytics_graph(llm: Optional[LLMClient] = None, conn: Optional[Any] = None):
    """Compile and return the LangGraph StateGraph."""
    client = llm or LLMClient()

    def _sql_node(state: AgentState) -> Dict[str, Any]:
        return run_sql_agent(state, llm=client, conn=conn)

    def _ml_node(state: AgentState) -> Dict[str, Any]:
        return run_ml_agent(state, conn=conn)

    def _insights_node(state: AgentState) -> Dict[str, Any]:
        return run_insights_agent(state, llm=client)

    def _after_router(state: AgentState) -> str:
        domain = state.get("domain")
        if domain in ("blocked", "greeting", "ambiguous", "out_of_scope"):
            return "response_generator"
        if state.get("needs_sql"):
            return "sql_agent"
        return "ml_agent"

    def _after_sql(state: AgentState) -> str:
        if state.get("sql_error") and int(state.get("retry_count") or 0) <= MAX_SQL_RETRIES:
            return "sql_agent"
        if state.get("needs_ml"):
            return "ml_agent"
        return "insights_agent"

    graph = StateGraph(AgentState)
    graph.add_node("router", route_query)
    graph.add_node("sql_agent", _sql_node)
    graph.add_node("ml_agent", _ml_node)
    graph.add_node("insights_agent", _insights_node)
    graph.add_node("visualization_agent", run_visualization_agent)
    graph.add_node("verification_agent", run_verification_agent)
    graph.add_node("response_generator", run_response_generator)

    graph.set_entry_point("router")
    graph.add_conditional_edges(
        "router",
        _after_router,
        {"response_generator": "response_generator", "sql_agent": "sql_agent", "ml_agent": "ml_agent"},
    )
    graph.add_conditional_edges(
        "sql_agent",
        _after_sql,
        {"sql_agent": "sql_agent", "ml_agent": "ml_agent", "insights_agent": "insights_agent"},
    )
    graph.add_edge("ml_agent", "insights_agent")
    graph.add_edge("insights_agent", "visualization_agent")
    graph.add_edge("visualization_agent", "verification_agent")
    graph.add_edge("verification_agent", "response_generator")
    graph.add_edge("response_generator", END)

    return graph.compile()


def ask_analytics_assistant(
    question: str,
    history: Optional[List[Dict[str, str]]] = None,
    llm: Optional[LLMClient] = None,
    conn: Optional[Any] = None,
) -> AgentState:
    """Invoke the compiled LangGraph workflow for a single user turn."""
    client = llm or LLMClient()
    compiled = build_analytics_graph(llm=client, conn=conn)
    trimmed_history = (history or [])[-MAX_HISTORY_TURNS:]
    initial_state: AgentState = {
        "question": question,
        "history": trimmed_history,
        "workflow_steps": [],
        "data_sources": [],
        "llm_mode": client.mode,
    }
    return compiled.invoke(initial_state)
