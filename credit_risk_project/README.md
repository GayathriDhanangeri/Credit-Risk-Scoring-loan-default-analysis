# Credit Risk Scoring & Loan Default Analysis (Project 03)

Transparent probability-of-default (PD) model, portfolio SQL summaries, and a Power BI risk-monitoring build kit.
**Data is synthetic and anonymised by construction** (no real borrowers); it deliberately contains dirty records and leakage columns.

## Quick start
```bash
pip install -r requirements.txt
python src/generate_data.py   # raw synthetic data (data/raw/loans_raw.csv)
python src/pipeline.py        # clean, EDA, models, evaluation, Power BI tables, saved model
python src/run_sql.py         # SQL summaries + reconciliation against pandas (asserts totals match)
python src/make_reports.py    # regenerate Markdown reports
jupyter notebook notebooks/credit_risk_analysis.ipynb
```
All outputs are already generated in this ZIP; the notebook is saved without outputs, so run it to see results.

## Deliverables (per the brief)
| Requirement | Where |
|---|---|
| Data-quality report | `reports/data_quality_report.md`, `reports/data_quality_log.csv` |
| Analysis notebook | `notebooks/credit_risk_analysis.ipynb` (+ `src/credit_risk.py`, `src/pipeline.py`) |
| SQL scripts | `sql/01_schema.sql`, `02_portfolio_summaries.sql`, `03_reconciliation.sql`; results in `reports/sql_results/` |
| Model comparison & evaluation | `models/model_comparison.csv`, `reports/model_evaluation.md`, `reports/figures/` |
| Saved model | `models/final_model.joblib`, `models/model_metadata.json` |
| Documented risk drivers | `reports/model_evaluation.md`, `reports/logistic_odds_ratios.csv`, `reports/default_rate_by_segment.csv` |
| Power BI portfolio dashboard | `powerbi/` (ETL in M, DAX, theme, page-by-page guide) + data in `data/processed/powerbi/` |

## Key definitions
* **Target:** `default_24m` = charged off within 24 months of issue. Labelled only for loans issued <= 2020-12-31 (>= 24 months of history at the 2022-12-31 extract).
* **Prediction timing:** at approval. Excluded as leakage: `total_recovered`, `last_payment_date`, `loan_status`.
* **Split (time-aware):** train 2017-18, validation 2019 (tuning + threshold), test 2020 (unseen).
* **Cost assumptions:** false approval = 50% of loan amount; false decline = 10% forgone margin (edit in `credit_risk.py`).

## Headline results (test, 2020 cohort)
Logistic Regression (selected, ROC-AUC 0.708) ~ Random Forest (0.710) > Decision Tree (0.685). Credit score, DTI and interest rate are the strongest drivers. The PD model under-predicts in the 2020 stress cohort, which is a drift signal to monitor.

## Power BI
`.pbix` files cannot be generated outside Power BI Desktop (Windows). Follow `powerbi/03_dashboard_build_guide.md`. Reference numbers to check against: 23,970 loans, $411,473,400 exposure, 19,303 labelled loans, 1,495 defaults (7.74%).
