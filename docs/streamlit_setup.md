# Streamlit Application Setup

1. Ensure MySQL `ecommerce` is populated (`scripts/load_csv_to_mysql.py`, `ml.train_all`) and `scripts/setup_readonly_user.py` has been run.
2. Optionally configure `GROQ_API_KEY` in `.env` (otherwise the app runs in explicit `deterministic` fallback mode).
3. Launch the 7-page application:
   ```bash
   python -m streamlit run streamlit_app.py
   ```
4. Open `http://localhost:8501` in your browser.
