"""Load the cleaned portfolio into SQLite, run the SQL scripts, export results and reconcile with pandas."""
import re, sqlite3, sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
DB, OUT = ROOT / "data" / "processed" / "credit_risk.db", ROOT / "reports" / "sql_results"
OUT.mkdir(parents=True, exist_ok=True)

def run_file(con, path):
    out = {}
    for block in re.split(r"-- name: ", path.read_text())[1:]:
        name, sql = block.split("\n", 1)
        out[name.strip()] = pd.read_sql_query(sql, con)
    return out

def main():
    fact = pd.read_csv(ROOT / "data/processed/powerbi/fact_loans.csv")
    DB.unlink(missing_ok=True); con = sqlite3.connect(DB)
    con.executescript((ROOT / "sql/01_schema.sql").read_text())
    fact.to_sql("loans", con, if_exists="append", index=False)
    for f in ["02_portfolio_summaries.sql", "03_reconciliation.sql"]:
        for name, df in run_file(con, ROOT / "sql" / f).items():
            df.to_csv(OUT / f"{name}.csv", index=False)
    s = pd.read_csv(OUT / "sql_totals.csv").iloc[0]; p = pd.read_csv(OUT / "sql_purpose_loans.csv")
    py_p = fact.groupby("purpose").agg(loans=("loan_id", "count"), exposure=("loan_amount", "sum")).reset_index().sort_values("purpose")
    checks = [("total loans", s.loans, len(fact)), ("total exposure", s.exposure, round(fact.loan_amount.sum(), 2)),
              ("labelled loans", s.labelled_loans, fact.is_default.notna().sum()), ("defaults", s.defaults, fact.is_default.sum()),
              ("purpose loans (all match)", int(p.loans.sum()), int(py_p.loans.sum())),
              ("purpose exposure by group match", int((p.exposure.round(2).values == py_p.exposure.round(2).values).all()), 1)]
    rec = pd.DataFrame(checks, columns=["check", "sql_value", "python_value"]); rec["match"] = (rec.sql_value - rec.python_value).abs() < 0.01
    rec.to_csv(ROOT / "reports" / "sql_reconciliation.csv", index=False); print(rec.to_string())
    assert rec.match.all(), "SQL and Python totals do not reconcile"

if __name__ == "__main__":
    main()
