"""
ai/response_generator.py
------------------------
Response Generator node: handles natural conversational replies (greetings,
ambiguous prompts, out-of-scope) without SQL, and finalizes grounded analytical
responses.
"""

from __future__ import annotations

from typing import Any, Dict

from ai.state import AgentState


def run_response_generator(state: AgentState) -> Dict[str, Any]:
    steps = list(state.get("workflow_steps") or [])
    domain = state.get("domain")

    if domain == "blocked":
        steps.append("Response Generator: returned security refusal")
        return {
            "answer": state.get("answer") or "Request blocked by security policy.",
            "llm_mode": "router",
            "llm_calls": 0,
            "workflow_steps": steps,
        }

    if domain == "greeting":
        q = (state.get("question") or "").strip().lower()
        steps.append("Response Generator: natural conversational reply (no SQL executed)")
        if any(w in q for w in ("thank", "thx", "shukriya", "dhanyawad")):
            msg = "You're welcome! Feel free to ask any other questions about Olist revenue, customers, forecasts, or recommendations."
        elif any(w in q for w in ("bye", "goodbye", "alvida")):
            msg = "Goodbye! Come back anytime you want to explore the E-Commerce Intelligence Platform."
        elif any(w in q for w in ("how are", "how r u", "kaise ho", "kya haal")):
            msg = (
                "I'm doing great, thank you for asking! I'm ready to help you analyze the Olist e-commerce dataset.\n\n"
                "Try asking: *\"What is the total historical revenue?\"* or *\"Which product category generates the highest revenue?\"*"
            )
        elif any(w in q for w in ("who are", "who r", "aap kaun", "what can", "kya kar")):
            msg = (
                "I'm your **AI E-Commerce Analytics Assistant** powered by LangGraph and SQLGlot.\n\n"
                "I can answer questions about:\n"
                "- **Revenue & Orders:** *\"What is the total historical revenue?\"*\n"
                "- **Categories & Sellers:** *\"Which product category generates the highest revenue?\"*\n"
                "- **Customers & Retention:** *\"How can we improve repeat purchases?\"*\n"
                "- **Forecasts & Basket Rules:** *\"What is the forecasted revenue for the next 30 days?\"*"
            )
        else:
            msg = (
                "Hello! Namaste! I'm your **AI E-Commerce Analytics Assistant** for the Olist dataset.\n\n"
                "You can ask me about:\n"
                "- **Revenue & Orders:** *\"What is the total historical revenue?\"*\n"
                "- **Categories & Sellers:** *\"Which product category generates the highest revenue?\"*\n"
                "- **Customers & Retention:** *\"How can we improve repeat purchases?\"*\n"
                "- **Forecasts & Basket Rules:** *\"What is the forecasted revenue for the next 30 days?\"*"
            )
        return {
            "answer": msg,
            "llm_mode": "router",
            "llm_calls": 0,
            "workflow_steps": steps,
        }

    if domain == "ambiguous":
        steps.append("Response Generator: clarification prompt (no SQL executed)")
        return {
            "answer": (
                "I'd be happy to help! Could you share which specific metric or business area you'd like to explore?\n\n"
                "For example, you can ask:\n"
                "- *\"What is the total revenue and average order value?\"*\n"
                "- *\"Show the top 10 product categories by revenue.\"*\n"
                "- *\"What percentage of orders are delivered late?\"*"
            ),
            "llm_mode": "router",
            "llm_calls": 0,
            "workflow_steps": steps,
        }

    if domain == "out_of_scope":
        steps.append("Response Generator: out-of-scope notice (no SQL executed)")
        return {
            "answer": (
                "I'm specialized in analyzing the **Brazilian Olist E-Commerce Intelligence Platform** "
                "(sales, orders, product categories, customer segments, delivery SLAs, forecasts, and product recommendations). "
                "Please ask a question related to these e-commerce analytics topics."
            ),
            "llm_mode": "router",
            "llm_calls": 0,
            "workflow_steps": steps,
        }

    if state.get("sql_error"):
        msg = f"I could not complete the query safely: {state['sql_error']}"
        steps.append("Response Generator: returned error message")
        return {"answer": msg, "workflow_steps": steps}

    insights = state.get("insights") or "No insights generated."
    steps.append("Response Generator: finalized response")
    return {"answer": insights, "workflow_steps": steps}
