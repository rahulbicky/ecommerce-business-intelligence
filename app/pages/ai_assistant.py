"""Page 6: Agentic AI Assistant (LangGraph + Secure Text-to-SQL)."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from ai.graph import ask_analytics_assistant
from ai.llm_provider import LLMClient
from app.charts import render_chart_from_spec
from app.components import render_safe_csv_download


SUGGESTED_QUESTIONS = [
    "What is the total historical revenue?",
    "Show the top 10 product categories by revenue.",
    "Which states generate the highest revenue?",
    "What percentage of orders are delivered late?",
    "Compare customer segments.",
    "What is the forecasted revenue for the next 30 days?",
    "Which products are frequently purchased together?",
]


def render() -> None:
    st.header("Agentic AI Analytics Assistant (LangGraph)")
    client = LLMClient()
    st.caption(f"LLM Mode: `{client.mode}` (Read-Only MySQL Account + SQLGlot AST Security)")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    col_q, col_rst = st.columns([4, 1])
    chosen = col_q.selectbox("Suggested Business Questions", [""] + SUGGESTED_QUESTIONS)
    if col_rst.button("Reset Conversation"):
        st.session_state.chat_history = []
        st.rerun()

    for turn in st.session_state.chat_history:
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])

    prompt = st.chat_input("Ask a question about Olist sales, customers, forecasts, or recommendations...")
    if not prompt and chosen:
        if st.button("Run Selected Question"):
            prompt = chosen

    if prompt:
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Running LangGraph multi-agent workflow..."):
                result = ask_analytics_assistant(prompt, history=st.session_state.chat_history[:-1])
            st.markdown(result.get("answer", ""))

            if result.get("chart_spec"):
                fig = render_chart_from_spec(result["chart_spec"])
                if fig is not None:
                    st.plotly_chart(fig, use_container_width=True)

            if result.get("sql_result"):
                df_res = pd.DataFrame(result["sql_result"])
                st.dataframe(df_res, use_container_width=True)
                render_safe_csv_download(df_res, "ai_query_results.csv")

            with st.expander("Workflow Trace, Generated SQL & Verification"):
                st.write("**Workflow Steps:**", result.get("workflow_steps", []))
                st.write("**Verified:**", result.get("verified", False))
                st.write("**Verification Notes:**", result.get("verification_notes", []))
                if result.get("sql_query"):
                    st.code(result["sql_query"], language="sql")

        st.session_state.chat_history.append({"role": "assistant", "content": result.get("answer", "")})
