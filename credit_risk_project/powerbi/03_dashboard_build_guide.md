# Power BI build guide (about 15–20 minutes)

Power BI Desktop (Windows) is required to create the `.pbix`. Everything it needs is in this folder and `data/processed/powerbi/`.

## 1. Load data (ETL)
1. Home → Transform data → Manage Parameters → new Text parameter `DataFolder` = path to `data/processed/powerbi/` (ending with `\`).
2. Create the queries in `01_power_query_etl.m` (fact_loans, dim_date, dim_purpose, dim_risk_band, plus model_comparison, threshold_tradeoff, feature_importance, calibration).
3. Close & Apply. View → Themes → Browse → `theme.json`.

## 2. Model (Model view)
| From (many) | To (one) | Direction |
|---|---|---|
| fact_loans[issue_date] | dim_date[Date] | single |
| fact_loans[purpose] | dim_purpose[purpose] | single |
| fact_loans[risk_band] | dim_risk_band[risk_band] | single |

Leave `model_comparison`, `threshold_tradeoff`, `feature_importance`, `calibration` unrelated. Mark dim_date as a date table. Sort `MonthName` by `MonthNumber`, `risk_band` by `sort_order`. Hide fact ID/helper columns.

## 3. Measures
Create an empty table `_Measures` and paste measures from `02_dax_measures.dax`. Format: rates as %, exposure as $ #,0.

## 4. Pages
**Page 1 — Portfolio Overview.** Cards: Loan Count, Total Exposure, Avg Loan Size, Default Rate, Avg Predicted PD, High Risk Share %. Line/column: Total Exposure by dim_date[YearMonth]. Donut: Exposure by loan_status. Slicers: dim_date[Year], dim_purpose[purpose_group], fact_loans[term_label], fact_loans[home_ownership], fact_loans[credit_band]. Text box: `Report Subtitle`.

**Page 2 — Segment Risk.** Bar: Default Rate by purpose (conditional-format red if Elevated Risk Flag = "Elevated"; add a constant line at Portfolio Default Rate). Clustered column: Default Rate by term_label and purpose_group. Matrix heat-map: credit_band (rows) × dti_band (columns), value Default Rate, colour scale. Table: segment, Labelled Loans, Default Rate, Default Rate vs Portfolio (pp), Expected Loss (Est.).

**Page 3 — Vintage & Trend.** Line: Default Rate by vintage_quarter (filter `split` ≠ "unlabelled" — those loans have no 24-month outcome). Column: Loan Count by vintage_quarter. Cards: Default Rate YoY (pp). Annotation: 2020 vintage shows a stress cohort.

**Page 4 — Model & Threshold.** Table from `model_comparison` (ROC_AUC, PR_AUC, Brier, Precision, Recall, F1, Expected_cost). Bar: `feature_importance` auc_drop. Line: `calibration` mean_predicted_pd vs observed_default_rate (add y=x reference). What-if slicer `Threshold` + cards Approval Rate @ Threshold, Recall @ Threshold, False Approvals @ Threshold, False Declines @ Threshold. Line chart from `threshold_tradeoff`: false_approvals & false_declines by threshold.

**Page 5 — Loan Drill-through (hidden).** Add drill-through fields: purpose, risk_band, vintage_quarter. Table: loan_id, issue_date, loan_amount, interest_rate, credit_score, dti, pd_score, risk_band, loan_status, is_default. Add a Back button. Right-click any bar on Pages 2/3 → Drill through → Loan Drill-through.

## 5. Quality checks (match the brief)
- Total Loan Count = 23,970 and Total Exposure = 411,473,400 (matches `reports/sql_reconciliation.csv`).
- Labelled Loans = 19,303; Defaulted Loans = 1,495; Default Rate ≈ 7.7 %.
- Slicers filter every page (Edit interactions to confirm). Visuals label PD as *estimates*.
- Publish: File → Save as `credit_risk_dashboard.pbix`.
