"""Reusable functions for the Credit Risk Scoring & Loan Default project."""
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (roc_auc_score, average_precision_score, brier_score_loss,
                             precision_score, recall_score, f1_score, confusion_matrix)

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "loans_raw.csv"
OBS_CUTOFF = pd.Timestamp("2022-12-31")      # data extraction date
PERF_WINDOW_M = 24                           # default = charged off within 24 months of issue
TRAIN_END, VAL_END, LABEL_END = "2018-12-31", "2019-12-31", "2020-12-31"
LOSS_ON_DEFAULT, FORGONE_MARGIN = 0.50, 0.10  # cost assumptions, as share of loan amount

NUM = ["loan_amount", "term_months", "interest_rate", "annual_income", "dti", "credit_score",
       "credit_history_years", "employment_length_years", "loan_to_income"]
CAT = ["purpose", "home_ownership"]
LEAKAGE = ["total_recovered", "last_payment_date", "loan_status"]   # post-approval information
RISK_BANDS = [0, .04, .07, .12, .20, 1.01]
RISK_LABELS = ["A - Very Low", "B - Low", "C - Medium", "D - High", "E - Very High"]

# ---------------------------------------------------------------- load / validate / clean
def load_raw(path=RAW):
    return pd.read_csv(path)

def validate_and_clean(raw):
    """Return (clean_df, log). Every rule logs how many records it touched."""
    log, df = [], raw.copy()
    def note(step, n, action): log.append({"step": step, "records": int(n), "action": action})
    note("Raw rows", len(df), "loaded")

    canon = {"purpose": None, "loan_status": {"Charged Off", "Fully Paid", "Current"},
             "home_ownership": {"RENT", "MORTGAGE", "OWN"}}
    for c in ["purpose", "loan_status", "home_ownership"]:          # inconsistent categories
        before = df[c].astype(str)
        df[c] = before.str.strip().str.lower().str.replace(r"\s+", "_", regex=True)
        if canon[c] is None:   # purpose: canonical values are already lower_snake_case
            changed = (before != df[c]).sum()
        else:
            changed = (~before.isin(canon[c])).sum()
        note(f"Inconsistent '{c}' labels", changed, "trim / lower-case / underscore, mapped to canonical")
    df["loan_status"] = df["loan_status"].map({"charged_off": "Charged Off", "fully_paid": "Fully Paid",
                                               "current": "Current"})
    df["home_ownership"] = df["home_ownership"].str.upper()

    dup = df.duplicated().sum(); df = df.drop_duplicates()
    dup_id = df.duplicated("loan_id").sum(); df = df.drop_duplicates("loan_id")
    note("Exact duplicate rows", dup, "dropped"); note("Duplicate loan_id (non-exact)", dup_id, "dropped")

    d = pd.to_datetime(df["issue_date"], errors="coerce", format="%Y-%m-%d")
    note("Invalid issue_date", d.isna().sum(), "dropped (cannot assign vintage)")
    df["issue_date"] = d; df = df.dropna(subset=["issue_date"])
    df["last_payment_date"] = pd.to_datetime(df["last_payment_date"], errors="coerce")

    rules = {"dti": (df.dti < 0) | (df.dti > 60), "annual_income": df.annual_income <= 0,
             "credit_score": (df.credit_score < 300) | (df.credit_score > 850)}
    for col, bad in rules.items():
        note(f"Impossible {col}", bad.sum(), "set to NaN (imputed inside the model pipeline)")
        df.loc[bad, col] = np.nan
    for col in ["annual_income", "credit_history_years", "employment_length_years", "dti", "credit_score"]:
        df[f"{col}_missing"] = df[col].isna().astype(int)
        note(f"Missing {col} (after rules)", df[col].isna().sum(), "flag column added; median-imputed on train only")
    note("Clean rows", len(df), "final")
    return df.reset_index(drop=True), pd.DataFrame(log)

# ---------------------------------------------------------------- feature engineering
def engineer_features(df):
    df = df.copy()
    df["loan_to_income"] = df.loan_amount / df.annual_income.where(df.annual_income > 0)
    df["dti_band"] = pd.cut(df.dti, [-.1, 10, 20, 30, 40, 100],
                            labels=["0-10", "10-20", "20-30", "30-40", "40+"])
    df["income_band"] = pd.cut(df.annual_income, [0, 40e3, 70e3, 100e3, 150e3, 1e7],
                               labels=["<40k", "40-70k", "70-100k", "100-150k", "150k+"])
    df["credit_band"] = pd.cut(df.credit_score, [0, 620, 660, 700, 740, 900],
                               labels=["<620", "620-659", "660-699", "700-739", "740+"])
    df["term_label"] = df.term_months.astype(int).astype(str) + " months"
    df["vintage_year"] = df.issue_date.dt.year
    df["vintage_quarter"] = df.issue_date.dt.year.astype(str) + "-Q" + df.issue_date.dt.quarter.astype(str)
    months = ((df.last_payment_date.dt.year - df.issue_date.dt.year) * 12
              + df.last_payment_date.dt.month - df.issue_date.dt.month)
    # TARGET (timing explicit): default_24m = 1 if charged off within 24 months of issue.
    # Only loans with >= 24 months of seasoning at the extract date are labelled; others stay NaN.
    seasoned = df.issue_date <= (OBS_CUTOFF - pd.DateOffset(months=PERF_WINDOW_M))
    df["default_24m"] = np.where(seasoned, ((df.loan_status == "Charged Off") & (months <= PERF_WINDOW_M)).astype(float), np.nan)
    df["split"] = np.select([df.issue_date <= TRAIN_END, df.issue_date <= VAL_END, df.issue_date <= LABEL_END],
                            ["train", "validation", "test"], default="unlabelled")
    return df

# ---------------------------------------------------------------- IQR helper
def iqr_outliers(s):
    q1, q3 = s.quantile([.25, .75]); i = q3 - q1
    lo, hi = q1 - 1.5 * i, q3 + 1.5 * i
    return pd.Series({"Q1": q1, "Median": s.median(), "Q3": q3, "IQR": i, "lower_fence": lo,
                      "upper_fence": hi, "n_outliers": int(((s < lo) | (s > hi)).sum()),
                      "pct_outliers": round(100 * ((s < lo) | (s > hi)).mean(), 2)})

# ---------------------------------------------------------------- modelling
def preprocessor(scale):
    num = [Pipeline([("imp", SimpleImputer(strategy="median"))] + ([("sc", StandardScaler())] if scale else []))]
    return ColumnTransformer([("num", num[0], NUM), ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)])

def make_model(name, **p):
    if name == "Logistic Regression":
        return Pipeline([("pre", preprocessor(True)), ("clf", LogisticRegression(max_iter=2000, **p))])
    if name == "Decision Tree":
        return Pipeline([("pre", preprocessor(False)), ("clf", DecisionTreeClassifier(random_state=42, **p))])
    return Pipeline([("pre", preprocessor(False)),
                     ("clf", RandomForestClassifier(random_state=42, n_jobs=-1, **p))])

GRIDS = {"Logistic Regression": [{"C": c} for c in [0.01, 0.1, 1, 10]],
         "Decision Tree": [{"max_depth": d, "min_samples_leaf": l} for d in [3, 4, 6] for l in [50, 150, 300]],
         "Random Forest": [{"n_estimators": 250, "max_depth": d, "min_samples_leaf": l}
                           for d in [6, 10] for l in [30, 80]]}

def cost_of(y, pred, amt):
    """Expected loss: false approval loses LOSS_ON_DEFAULT*amount; false decline loses FORGONE_MARGIN*amount."""
    fa = (pred == 0) & (y == 1); fd = (pred == 1) & (y == 0)
    return float((fa * LOSS_ON_DEFAULT * amt).sum() + (fd * FORGONE_MARGIN * amt).sum())

def best_threshold(y, p, amt, grid=np.arange(0.03, 0.80, 0.01)):
    costs = [cost_of(y, (p >= t).astype(int), amt) for t in grid]
    return float(grid[int(np.argmin(costs))])

def metrics(y, p, thr, amt):
    pred = (p >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred).ravel()
    return {"threshold": round(thr, 2), "ROC_AUC": roc_auc_score(y, p), "PR_AUC": average_precision_score(y, p),
            "Brier": brier_score_loss(y, p), "Precision": precision_score(y, pred, zero_division=0),
            "Recall": recall_score(y, pred), "F1": f1_score(y, pred),
            "TP": tp, "FP_false_decline": fp, "FN_false_approval": fn, "TN": tn,
            "Expected_cost": cost_of(y, pred, amt)}

def tradeoff_table(y, p, amt, thresholds=np.round(np.arange(0.05, 0.61, 0.025), 3)):
    rows = []
    for t in thresholds:
        pred = (p >= t).astype(int); appr = pred == 0
        rows.append({"threshold": t, "approval_rate": appr.mean(),
                     "default_rate_among_approved": y[appr].mean() if appr.any() else np.nan,
                     "recall_defaults_caught": recall_score(y, pred), "precision": precision_score(y, pred, zero_division=0),
                     "false_approvals": int(((pred == 0) & (y == 1)).sum()),
                     "false_declines": int(((pred == 1) & (y == 0)).sum()),
                     "expected_cost": cost_of(y, pred, amt)})
    return pd.DataFrame(rows)

def risk_band(pd_series):
    return pd.cut(pd_series, RISK_BANDS, labels=RISK_LABELS, right=False)
