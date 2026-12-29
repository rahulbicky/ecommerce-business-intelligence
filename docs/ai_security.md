# AI & Text-to-SQL Security Controls

1. **Dedicated Least-Privilege MySQL User (`sql/readonly_user.sql`):**
   - `ecommerce_readonly@localhost` has **only `SELECT`** on the 16 approved analytics views and ML summary tables (no `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `GRANT`, or access to `etl_load_log` / system schemas).
2. **SQLGlot AST Validation (`ai/sql_validator.py`):**
   - Single-statement `SELECT` / `WITH` CTE queries only.
   - Blocks write/DDL AST nodes, `information_schema` / `mysql` / `performance_schema` / `sys`, unapproved tables, `INTO OUTFILE` / `DUMPFILE`, and dangerous functions (`SLEEP`, `BENCHMARK`, `LOAD_FILE`, `USER`, `VERSION`).
   - Enforces `LIMIT 200` maximum rows and `5000ms` session `max_execution_time`.
3. **Prompt-Injection Guardrails:** Blocks instruction-override, credential-exfiltration, and DDL patterns at the Query Router before SQL generation.
4. **PII Protection:** Aggregated CSV downloads strip `customer_unique_id`, `customer_id`, and `customer_zip_code_prefix`.
