-- Portfolio table. Dialect: SQLite (run via src/run_sql.py). Notes for SQL Server / PostgreSQL at bottom.
DROP TABLE IF EXISTS loans;
CREATE TABLE loans (
    loan_id TEXT PRIMARY KEY, issue_date TEXT NOT NULL, loan_amount REAL, term_months INTEGER, term_label TEXT,
    interest_rate REAL, annual_income REAL, dti REAL, dti_band TEXT, credit_score REAL, credit_band TEXT,
    income_band TEXT, credit_history_years REAL, employment_length_years REAL, loan_to_income REAL,
    home_ownership TEXT, purpose TEXT, loan_status TEXT, vintage_year INTEGER, vintage_quarter TEXT,
    split TEXT, is_default REAL,           -- 1/0 for seasoned loans, NULL when outcome window not complete
    is_charged_off INTEGER, exposure_flag_active INTEGER, pd_score REAL, risk_band TEXT, predicted_decline INTEGER
);
-- Loaded from data/processed/powerbi/fact_loans.csv by src/run_sql.py
-- Portability: strftime('%Y-%m', issue_date) -> FORMAT(issue_date,'yyyy-MM') (SQL Server) / TO_CHAR(issue_date,'YYYY-MM') (PostgreSQL)
