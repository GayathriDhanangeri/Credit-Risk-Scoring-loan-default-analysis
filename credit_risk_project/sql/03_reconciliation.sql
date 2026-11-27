-- name: sql_totals
SELECT COUNT(*) AS loans, ROUND(SUM(loan_amount), 2) AS exposure,
       SUM(CASE WHEN is_default IS NOT NULL THEN 1 ELSE 0 END) AS labelled_loans,
       SUM(COALESCE(is_default, 0)) AS defaults
FROM loans;
-- name: sql_purpose_loans
SELECT purpose, COUNT(*) AS loans, ROUND(SUM(loan_amount), 2) AS exposure FROM loans GROUP BY purpose ORDER BY purpose;
