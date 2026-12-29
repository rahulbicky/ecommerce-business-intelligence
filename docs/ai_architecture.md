# Agentic AI Architecture (LangGraph)

```mermaid
flowchart LR
    U["User Question + Session History"] --> R["Query Router"]
    R -->|blocked| RG["Response Generator (Refusal)"]
    R -->|needs_sql| SQL["SQL Analytics Agent (SQLGlot + Read-Only MySQL)"]
    R -->|needs_ml| ML["ML Agent (Precomputed MySQL ML Tables)"]
    SQL -->|sql_error & retries <= 2| SQL
    SQL -->|needs_ml| ML
    SQL --> INS["Business Insights Agent"]
    ML --> INS
    INS --> VIZ["Visualization Agent (Plotly Spec)"]
    VIZ --> VER["Verification Agent (Numeric Grounding)"]
    VER --> RG
```

- **State (`ai/state.py`):** Tracks `question`, trimmed `history`, `domain`, `sql_query`, `sql_result`, `ml_result`, `insights`, `chart_spec`, `verified`, `verification_notes`, `workflow_steps`, and `retry_count`.
- **LLM Provider (`ai/llm_provider.py`):** Supports `groq` (`llama-3.3-70b-versatile` default, configurable via `GROQ_MODEL`), optional local `ollama`, and an explicit `deterministic` analytics fallback when no `GROQ_API_KEY` is configured.
