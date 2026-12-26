# Zippto Night Owl
Answer: stop the free night delivery; keep night where density covers the store cost. See report.pdf.

1. Put the dataset CSVs in `raw/`.
2. `python run.py` (cleaning + 12 questions, `answers.md`), then `python analysis.py` (experiment, habit, forecast).
3. `streamlit run app.py` (dashboard; uses the committed `data/orders.parquet`).

SQL is in `sql/`. Built with AI assistance (Claude); see the AI judgment section of the report.
