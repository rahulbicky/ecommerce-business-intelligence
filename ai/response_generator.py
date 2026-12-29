"""
ai/response_generator.py
------------------------
Response Generator node: assembles the final grounded business response
with observed metrics, data sources, and verification notes.
"""

from __future__ import annotations

from typing import Any, Dict

from ai.state import AgentState


def run_response_generator(state: AgentState) -> Dict[str, Any]:
    steps = list(state.get("workflow_steps") or [])

    if state.get("domain") == "blocked":
        steps.append("Response Generator: returned security refusal")
        return {"answer": state.get("answer") or "Request blocked by security policy.", "workflow_steps": steps}

    if state.get("sql_error"):
        msg = f"I could not complete the query safely: {state['sql_error']}"
        steps.append("Response Generator: returned error message")
        return {"answer": msg, "workflow_steps": steps}

    insights = state.get("insights") or "No insights generated."
    sources = ", ".join(state.get("data_sources") or []) or "none"
    notes = "; ".join(state.get("verification_notes") or [])
    mode = state.get("llm_mode", "deterministic")

    answer = (
        f"{insights}\n\n"
        f"**Data Sources:** `{sources}` | **Mode:** `{mode}`\n"
        f"**Verification:** {notes}"
    )
    steps.append("Response Generator: finalized response")
    return {"answer": answer, "workflow_steps": steps}
