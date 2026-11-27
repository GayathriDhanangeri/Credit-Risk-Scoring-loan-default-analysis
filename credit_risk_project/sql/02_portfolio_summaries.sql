-- name: monthly_portfolio
-- Monthly origination volume, exposure and default rate (default rate only over seasoned, labelled loans)
SELECT strftime('%Y-%m', issue_date) AS issue_month,
       COUNT(*) AS loans, ROUND(SUM(loan_amount), 0) AS exposure, ROUND(AVG(loan_amount), 0) AS avg_loan_size,
       SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END) AS labelled_loans,
       SUM(COALESCE(is_default, 0)) AS defaults,
       ROUND(1.0 * SUM(COALESCE(is_default, 0)) / NULLIF(SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END), 0), 4) AS default_rate
FROM loans GROUP BY 1 ORDER BY 1;

-- name: purpose_portfolio
SELECT purpose, COUNT(*) AS loans, ROUND(SUM(loan_amount), 0) AS exposure,
       ROUND(AVG(interest_rate), 2) AS avg_rate,
       ROUND(1.0 * SUM(COALESCE(is_default, 0)) / NULLIF(SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END), 0), 4) AS default_rate
FROM loans GROUP BY purpose ORDER BY default_rate DESC;

-- name: purpose_by_term
SELECT purpose, term_label, COUNT(*) AS loans,
       ROUND(1.0 * SUM(COALESCE(is_default, 0)) / NULLIF(SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END), 0), 4) AS default_rate
FROM loans GROUP BY purpose, term_label ORDER BY purpose, term_label;

-- name: risk_segment_portfolio
SELECT risk_band, COUNT(*) AS loans, ROUND(SUM(loan_amount), 0) AS exposure,
       ROUND(AVG(pd_score), 4) AS avg_predicted_pd,
       ROUND(1.0 * SUM(COALESCE(is_default, 0)) / NULLIF(SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END), 0), 4) AS observed_default_rate
FROM loans GROUP BY risk_band ORDER BY risk_band;

-- name: status_portfolio
SELECT loan_status, COUNT(*) AS loans, ROUND(SUM(loan_amount), 0) AS exposure, ROUND(AVG(loan_amount), 0) AS avg_loan_size
FROM loans GROUP BY loan_status ORDER BY loans DESC;

-- name: vintage_cohorts
SELECT vintage_quarter, COUNT(*) AS loans, ROUND(SUM(loan_amount), 0) AS exposure,
       ROUND(1.0 * SUM(COALESCE(is_default, 0)) / NULLIF(SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END), 0), 4) AS default_rate_24m
FROM loans GROUP BY vintage_quarter ORDER BY vintage_quarter;

-- name: credit_dti_heatmap
SELECT credit_band, dti_band, COUNT(*) AS loans,
       ROUND(1.0 * SUM(COALESCE(is_default, 0)) / NULLIF(SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END), 0), 4) AS default_rate
FROM loans WHERE credit_band IS NOT NULL AND dti_band IS NOT NULL GROUP BY credit_band, dti_band ORDER BY credit_band, dti_band;
