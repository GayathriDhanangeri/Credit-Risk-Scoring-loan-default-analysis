"""Generate a SYNTHETIC loan-performance dataset (anonymised by construction).

Why synthetic: the brief allows anonymised or public data; no real borrower data is used.
The generator injects realistic data-quality problems (duplicates, missing values, impossible
values, inconsistent categories, invalid dates) so the cleaning step has real work to do.
It also includes post-approval columns (leakage traps) that modelling must exclude.

Assumptions (documented):
  * Observation cut-off date: 2022-12-31. Loans issued 2017-01 .. 2021-12.
  * Default = loan_status 'Charged Off'. 'Fully Paid' = non-default. 'Current' = outcome not yet
    known (right-censored) and is EXCLUDED from model training/evaluation.
  * Prediction timing: at loan approval (issue_date). Only application-time features are allowed.
"""
import numpy as np, pandas as pd
from pathlib import Path

RNG = np.random.default_rng(42)
N = 24000
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "loans_raw.csv"

def main():
    issue = pd.to_datetime("2017-01-01") + pd.to_timedelta(RNG.integers(0, 1826, N), unit="D")
    purposes = ["debt_consolidation", "credit_card", "home_improvement", "major_purchase",
                "small_business", "medical", "car", "vacation", "other"]
    p_probs = [0.38, 0.22, 0.09, 0.06, 0.07, 0.04, 0.05, 0.03, 0.06]
    purpose = RNG.choice(purposes, N, p=p_probs)
    term = RNG.choice([36, 60], N, p=[0.72, 0.28])
    income = np.exp(RNG.normal(11.0, 0.5, N)).round(-2).clip(15000, 400000)
    credit_score = np.clip(RNG.normal(695, 55, N), 540, 850).round()
    dti = np.clip(RNG.gamma(4.0, 4.5, N), 1, 55).round(2)
    loan_amount = (np.clip(income * RNG.uniform(0.08, 0.45, N), 1000, 40000) / 100).round() * 100
    hist = np.clip(RNG.gamma(3.5, 4.0, N), 1, 45).round(1)
    emp = np.clip(RNG.gamma(2.0, 3.2, N), 0, 10).round()
    home = RNG.choice(["RENT", "MORTGAGE", "OWN"], N, p=[0.45, 0.40, 0.15])
    # interest rate is set at approval from risk signals => legitimate application-time feature
    rate = np.clip(6.0 + (720 - credit_score) * 0.045 + dti * 0.07 + (term == 60) * 2.5
                   + RNG.normal(0, 1.2, N), 5.0, 29.0).round(2)

    purpose_eff = pd.Series(purpose).map({"small_business": 0.55, "medical": 0.35, "vacation": 0.30,
        "other": 0.20, "debt_consolidation": 0.10, "credit_card": 0.0, "car": -0.10,
        "major_purchase": -0.05, "home_improvement": -0.20}).values
    year_eff = np.where(pd.DatetimeIndex(issue).year == 2020, 0.35, 0.0)  # stress cohort
    lti = loan_amount / income
    logit = (-3.05 + 0.030 * dti - 0.0105 * (credit_score - 690) + 0.9 * lti + 0.055 * (rate - 12)
             + 0.45 * (term == 60) - 0.045 * emp - 0.012 * hist + purpose_eff + year_eff
             + 0.15 * (home == "RENT") + RNG.normal(0, 0.25, N))
    p_def = 1 / (1 + np.exp(-logit))
    defaulted = RNG.random(N) < p_def

    # Outcome timing / right-censoring at the observation cut-off
    cutoff = pd.Timestamp("2022-12-31")
    months_to_event = np.where(defaulted, RNG.integers(6, 30, N), term)
    outcome_date = pd.DatetimeIndex(issue) + pd.to_timedelta(months_to_event * 30.4, unit="D")
    known = outcome_date <= cutoff
    status = np.where(~known, "Current", np.where(defaulted, "Charged Off", "Fully Paid"))
    # recovery & last payment are POST-approval facts => leakage columns
    total_recovered = np.where(status == "Charged Off", loan_amount * RNG.uniform(0.05, 0.35, N), 0).round(2)
    last_pymnt = np.where(status == "Current", cutoff, outcome_date)

    df = pd.DataFrame({
        "loan_id": [f"LN{100000 + i}" for i in range(N)],
        "issue_date": pd.DatetimeIndex(issue).strftime("%Y-%m-%d"),
        "loan_amount": loan_amount, "term_months": term, "interest_rate": rate,
        "annual_income": income, "dti": dti, "credit_score": credit_score,
        "credit_history_years": hist, "employment_length_years": emp,
        "home_ownership": home, "purpose": purpose, "loan_status": status,
        "total_recovered": total_recovered,                                      # LEAKAGE
        "last_payment_date": pd.DatetimeIndex(last_pymnt).strftime("%Y-%m-%d"),  # LEAKAGE
    })

    # ---- inject data-quality issues ----
    n = len(df)
    df.loc[RNG.choice(n, int(.05 * n), replace=False), "employment_length_years"] = np.nan
    df.loc[RNG.choice(n, int(.015 * n), replace=False), "annual_income"] = np.nan
    df.loc[RNG.choice(n, int(.01 * n), replace=False), "credit_history_years"] = np.nan
    df.loc[RNG.choice(n, 40, replace=False), "dti"] = -RNG.uniform(1, 10, 40).round(2)
    df.loc[RNG.choice(n, 25, replace=False), "annual_income"] = 0
    df.loc[RNG.choice(n, 20, replace=False), "credit_score"] = RNG.choice([0, 999], 20)
    df.loc[RNG.choice(n, 30, replace=False), "issue_date"] = "2019-13-45"
    idx = RNG.choice(n, 400, replace=False)
    df.loc[idx, "purpose"] = [p.upper() if i % 2 else " " + p.replace("_", " ") + " "
                              for i, p in enumerate(df.loc[idx, "purpose"])]
    df.loc[RNG.choice(n, 150, replace=False), "loan_status"] = RNG.choice(
        ["charged off", "Fully paid", "CURRENT"], 150)
    df = pd.concat([df, df.sample(240, random_state=1)], ignore_index=True)       # duplicates
    df = df.sample(frac=1, random_state=7).reset_index(drop=True)
    df.to_csv(OUT, index=False)
    print(f"wrote {OUT} shape={df.shape}")

if __name__ == "__main__":
    main()
