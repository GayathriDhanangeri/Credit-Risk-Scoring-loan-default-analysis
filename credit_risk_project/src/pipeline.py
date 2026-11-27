"""End-to-end pipeline: clean -> features -> EDA -> models -> evaluation -> Power BI exports.
Run:  python src/generate_data.py && python src/pipeline.py
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, joblib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, seaborn as sns
from sklearn.calibration import calibration_curve
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_curve
sys.path.insert(0, str(Path(__file__).parent))
import credit_risk as cr

ROOT, FIG = cr.ROOT, cr.ROOT / "reports" / "figures"
PROC, PBI = ROOT / "data" / "processed", ROOT / "data" / "processed" / "powerbi"
PBI.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")

def main():
    # 1-2. load, validate, clean, engineer
    raw = cr.load_raw()
    clean, log = cr.validate_and_clean(raw)
    df = cr.engineer_features(clean)
    log.to_csv(ROOT / "reports" / "data_quality_log.csv", index=False)
    df.drop(columns=["total_recovered"]).to_csv(PROC / "loans_clean.csv", index=False)

    # 3. EDA / statistics
    lab = df[df.default_24m.notna()].copy()
    desc = df[["loan_amount", "annual_income", "dti", "interest_rate", "credit_score"]].describe(percentiles=[.05, .25, .5, .75, .95]).T
    desc.to_csv(ROOT / "reports" / "descriptive_statistics.csv")
    iqr = pd.DataFrame({c: cr.iqr_outliers(df[c].dropna()) for c in ["loan_amount", "annual_income", "dti", "interest_rate", "credit_score"]}).T
    iqr.to_csv(ROOT / "reports" / "iqr_outliers.csv")
    seg = {k: lab.groupby(k, observed=True).default_24m.agg(loans="count", default_rate="mean").reset_index()
           for k in ["purpose", "term_label", "dti_band", "income_band", "credit_band", "vintage_year", "home_ownership"]}
    pd.concat({k: v.rename(columns={k: "segment"}) for k, v in seg.items()}, names=["dimension"]).reset_index(level=0).to_csv(
        ROOT / "reports" / "default_rate_by_segment.csv", index=False)
    fig, ax = plt.subplots(2, 3, figsize=(16, 8)); base = lab.default_24m.mean()
    for a, k in zip(ax.ravel(), ["purpose", "term_label", "dti_band", "credit_band", "income_band", "vintage_year"]):
        s = seg[k].sort_values("default_rate") if k == "purpose" else seg[k]
        sns.barplot(data=s, y=k, x="default_rate", ax=a, color="#2b6cb0") if k == "purpose" else sns.barplot(data=s, x=k, y="default_rate", ax=a, color="#2b6cb0")
        a.axhline(base, color="red", ls="--", lw=1) if k != "purpose" else a.axvline(base, color="red", ls="--", lw=1)
        a.set_title(f"Default rate by {k}")
    plt.tight_layout(); plt.savefig(FIG / "eda_default_rates.png", dpi=110); plt.close()
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    for a, c in zip(ax, ["dti", "credit_score", "loan_amount"]):
        sns.boxplot(x=df[c], ax=a, color="#90cdf4"); a.set_title(f"{c} (IQR fences in iqr_outliers.csv)")
    plt.tight_layout(); plt.savefig(FIG / "eda_boxplots.png", dpi=110); plt.close()

    # 5. models: tune on validation (time-aware), select threshold on validation costs
    feats = cr.NUM + cr.CAT
    tr, va, te = (lab[lab.split == s] for s in ["train", "validation", "test"])
    results, fitted, val_thr = [], {}, {}
    for name, grid in cr.GRIDS.items():
        best = max(grid, key=lambda p: cr.roc_auc_score(va.default_24m, cr.make_model(name, **p).fit(tr[feats], tr.default_24m).predict_proba(va[feats])[:, 1]))
        m_val = cr.make_model(name, **best).fit(tr[feats], tr.default_24m)
        pv = m_val.predict_proba(va[feats])[:, 1]
        thr = cr.best_threshold(va.default_24m.values, pv, va.loan_amount.values)
        val_auc = cr.roc_auc_score(va.default_24m, pv)
        trva = pd.concat([tr, va])                          # refit on all labelled history before the test period
        final = cr.make_model(name, **best).fit(trva[feats], trva.default_24m)
        pt = final.predict_proba(te[feats])[:, 1]
        r = cr.metrics(te.default_24m.values, pt, thr, te.loan_amount.values)
        r.update({"model": name, "best_params": json.dumps(best), "val_ROC_AUC": val_auc}); results.append(r)
        fitted[name] = (final, pt, thr)
    comp = pd.DataFrame(results).set_index("model")
    comp.round(4).to_csv(ROOT / "models" / "model_comparison.csv")
    # baseline = predict the training default rate for everyone (no skill) for context
    final_name = comp.val_ROC_AUC.idxmax()    # chosen on validation, NOT on test
    final, p_test, thr = fitted[final_name]
    print(comp.round(4).T.to_string()); print("FINAL MODEL:", final_name, "threshold", thr)

    # 6. evaluation figures
    fig, ax = plt.subplots(1, 3, figsize=(17, 4.8))
    for n, (m, p, t) in fitted.items():
        fpr, tpr, _ = roc_curve(te.default_24m, p); ax[0].plot(fpr, tpr, label=f"{n} ({comp.loc[n, 'ROC_AUC']:.3f})")
        fr, mp = calibration_curve(te.default_24m, p, n_bins=10, strategy="quantile"); ax[1].plot(mp, fr, marker="o", label=n)
    ax[0].plot([0, 1], [0, 1], "k--"); ax[0].set(title="ROC curves (test, 2020 cohort)", xlabel="False positive rate", ylabel="True positive rate"); ax[0].legend()
    ax[1].plot([0, 1], [0, 1], "k--"); ax[1].set(title="Calibration (test)", xlabel="Mean predicted PD", ylabel="Observed default rate"); ax[1].legend()
    to = cr.tradeoff_table(te.default_24m.values, p_test, te.loan_amount.values)
    ax[2].plot(to.threshold, to.false_approvals, label="False approvals (missed defaults)"); ax[2].plot(to.threshold, to.false_declines, label="False declines")
    ax[2].axvline(thr, color="grey", ls=":"); ax[2].set(title=f"Threshold trade-off: {final_name}", xlabel="Decline if PD >= threshold"); ax[2].legend()
    plt.tight_layout(); plt.savefig(FIG / "model_evaluation.png", dpi=110); plt.close()

    # drivers: permutation importance on test + logistic odds ratios
    pi = permutation_importance(final, te[feats], te.default_24m, scoring="roc_auc", n_repeats=5, random_state=0, n_jobs=-1)
    imp = pd.DataFrame({"feature": feats, "auc_drop": pi.importances_mean}).sort_values("auc_drop", ascending=False)
    imp.to_csv(PBI / "feature_importance.csv", index=False)
    lr = fitted["Logistic Regression"][0]
    names = lr.named_steps["pre"].get_feature_names_out(); coef = lr.named_steps["clf"].coef_[0]
    pd.DataFrame({"feature": names, "coefficient": coef, "odds_ratio": np.exp(coef)}).sort_values("odds_ratio", ascending=False)\
        .to_csv(ROOT / "reports" / "logistic_odds_ratios.csv", index=False)
    fig, a = plt.subplots(figsize=(7, 4)); sns.barplot(data=imp, y="feature", x="auc_drop", color="#2b6cb0", ax=a)
    a.set_title("Permutation importance (drop in test ROC-AUC)"); plt.tight_layout(); plt.savefig(FIG / "feature_importance.png", dpi=110); plt.close()

    # 7. score the full portfolio + Power BI star schema
    df["pd_score"] = final.predict_proba(df[feats])[:, 1]
    df["risk_band"] = cr.risk_band(df.pd_score).astype(str)
    df["predicted_decline"] = (df.pd_score >= thr).astype(int)
    df["is_default"] = df.default_24m
    df["is_charged_off"] = (df.loan_status == "Charged Off").astype(int)
    df["exposure_flag_active"] = (df.loan_status == "Current").astype(int)
    fact = df[["loan_id", "issue_date", "loan_amount", "term_months", "term_label", "interest_rate", "annual_income", "dti",
               "dti_band", "credit_score", "credit_band", "income_band", "credit_history_years", "employment_length_years",
               "loan_to_income", "home_ownership", "purpose", "loan_status", "vintage_year", "vintage_quarter", "split",
               "is_default", "is_charged_off", "exposure_flag_active", "pd_score", "risk_band", "predicted_decline"]]
    fact.to_csv(PBI / "fact_loans.csv", index=False)
    dates = pd.DataFrame({"Date": pd.date_range("2017-01-01", "2022-12-31")})
    dates = dates.assign(Year=dates.Date.dt.year, Quarter="Q" + dates.Date.dt.quarter.astype(str),
                         MonthNumber=dates.Date.dt.month, MonthName=dates.Date.dt.strftime("%b"),
                         YearMonth=dates.Date.dt.strftime("%Y-%m"), YearQuarter=dates.Date.dt.year.astype(str) + "-Q" + dates.Date.dt.quarter.astype(str))
    dates.to_csv(PBI / "dim_date.csv", index=False)
    grp = {"small_business": "Business", "medical": "Personal", "vacation": "Personal", "other": "Personal",
           "debt_consolidation": "Refinance", "credit_card": "Refinance", "car": "Purchase",
           "major_purchase": "Purchase", "home_improvement": "Home"}
    pd.DataFrame({"purpose": list(grp), "purpose_group": list(grp.values())}).to_csv(PBI / "dim_purpose.csv", index=False)
    pd.DataFrame({"risk_band": cr.RISK_LABELS, "sort_order": range(1, 6),
                  "pd_from": cr.RISK_BANDS[:-1], "pd_to": cr.RISK_BANDS[1:]}).to_csv(PBI / "dim_risk_band.csv", index=False)
    comp.reset_index().round(4).to_csv(PBI / "model_comparison.csv", index=False)
    to.round(4).to_csv(PBI / "threshold_tradeoff.csv", index=False)
    cal_f, cal_m = calibration_curve(te.default_24m, p_test, n_bins=10, strategy="quantile")
    pd.DataFrame({"bin": range(1, 11), "mean_predicted_pd": cal_m, "observed_default_rate": cal_f}).round(4).to_csv(PBI / "calibration.csv", index=False)

    # persist model + metadata
    joblib.dump(final, ROOT / "models" / "final_model.joblib")
    meta = {"model": final_name, "features": feats, "threshold": thr, "target": "default_24m: charged off within 24 months of issue",
            "train_period": "issue <= 2019-12-31 (tuned on 2019; fit on 2017-2018 for tuning)", "test_period": "2020 issue cohort",
            "cost_assumptions": {"false_approval_loss_share": cr.LOSS_ON_DEFAULT, "false_decline_margin_share": cr.FORGONE_MARGIN},
            "risk_bands": dict(zip(cr.RISK_LABELS, zip(cr.RISK_BANDS[:-1], cr.RISK_BANDS[1:])))}
    json.dump(meta, open(ROOT / "models" / "model_metadata.json", "w"), indent=2)
    print(fact.risk_band.value_counts().sort_index()); print(lab.groupby(df.risk_band).default_24m.agg(["count", "mean"]))
    return df, comp, final_name, thr

if __name__ == "__main__":
    main()
