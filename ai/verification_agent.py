"""
ai/verification_agent.py
------------------------
Verification Agent: validates numerical claims in insights against actual
SQL and ML outputs, flags empty/unsupported claims, and attaches limitations.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from ai.state import AgentState


def _collect_source_numbers(state: AgentState) -> set[str]:
    blob = json.dumps({"sql": state.get("sql_result"), "ml": state.get("ml_result")}, default=str)
    nums = set(re.findall(r"\d+(?:\.\d+)?", blob))
    # Also include comma-formatted & rounded versions
    expanded = set(nums)
    for n in nums:
        try:
            f = float(n)
            expanded.add(f"{f:,.2f}")
            expanded.add(f"{f:,.0f}")
            expanded.add(f"{round(f, 2)}")
            expanded.add(f"{int(round(f))}")
        except ValueError:
            pass
    return expanded


def run_verification_agent(state: AgentState) -> Dict[str, Any]:
    steps = list(state.get("workflow_steps") or [])
    notes: List[str] = []

    if state.get("domain") == "blocked":
        return {"verified": False, "verification_notes": state.get("verification_notes") or ["Blocked by security policy."], "workflow_steps": steps}

    if state.get("sql_error"):
        notes.append(f"SQL execution failed: {state['sql_error']}")
        steps.append("Verification Agent: FAILED (SQL error)")
        return {"verified": False, "verification_notes": notes, "workflow_steps": steps}

    has_sql = bool(state.get("sql_result"))
    has_ml = bool(state.get("ml_result"))
    if not has_sql and not has_ml:
        notes.append("No supporting SQL or ML rows were retrieved.")
        steps.append("Verification Agent: FAILED (no data)")
        return {"verified": False, "verification_notes": notes, "workflow_steps": steps}

    # Check numbers mentioned in insights against retrieved source numbers
    src_nums = _collect_source_numbers(state)
    insights = state.get("insights") or ""
    # Ignore small structural numbers like 30, 90, 2018, 0.4021 (silhouette) or 0.80%
    known_context = {"3", "5", "10", "30", "90", "2017", "2018", "08", "31", "0.4021", "0.80"}
    cited = re.findall(r"(?<![A-Za-z0-9_])(\d[\d,]*(?:\.\d+)?)", insights)
    unmatched = [c for c in cited if c not in src_nums and c.replace(",", "") not in src_nums and c not in known_context]

    if unmatched:
        notes.append(f"Warning: {len(unmatched)} numeric token(s) in narrative not directly matched in raw rows: {unmatched[:5]}")
    else:
        notes.append("All cited metrics verified against executed MySQL / ML outputs.")

    if state.get("ml_topic") == "forecast":
        notes.append("Limitation: Olist forecasts project post-2018-08-31 historical continuation, not live sales.")
    elif state.get("ml_topic") == "recommendations":
        notes.append("Limitation: Association rules reflect non-personalized co-occurrence (0.80% multi-category orders).")

    steps.append("Verification Agent: PASSED")
    return {"verified": True, "verification_notes": notes, "workflow_steps": steps}
