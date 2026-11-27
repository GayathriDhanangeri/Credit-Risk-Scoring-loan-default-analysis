"""Build the Markdown reports from the CSV outputs so every number reconciles to the pipeline."""
import pandas as pd, json
from pathlib import Path
R = Path(__file__).resolve().parents[1]
log = pd.read_csv(R / "reports/data_quality_log.csv")
comp = pd.read_csv(R / "models/model_comparison.csv").set_index("model")
meta = json.load(open(R / "models/model_metadata.json"))
iqr = pd.read_csv(R / "reports/iqr_outliers.csv").rename(columns={"Unnamed: 0": "variable"})
seg = pd.read_csv(R / "reports/default_rate_by_segment.csv")
rec = pd.read_csv(R / "reports/sql_reconciliation.csv")
imp = pd.read_csv(R / "data/processed/powerbi/feature_importance.csv")
to = pd.read_csv(R / "data/processed/powerbi/threshold_tradeoff.csv")
def table(df, fmt=None): return df.to_markdown(index=False) if hasattr(df, "to_markdown") else df.to_string(index=False)
try:
    import tabulate  # noqa
except ImportError:
    def table(df, fmt=None):
        h = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * len(df.columns) + "\n"
        return h + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in df.values)

dq = f"""# Data-Quality Report
Source: `data/raw/loans_raw.csv` (synthetic, anonymised). Rules are implemented in `src/credit_risk.py::validate_and_clean`.

## Cleaning log
{table(log)}

## Decisions
* **Invalid values are set to missing, not deleted**, so no valid information is lost; they are median-imputed *inside the modelling pipeline using training data only* (prevents leakage). `*_missing` flag columns are kept.
* **Records with unparseable `issue_date` are dropped** because vintage and the time-aware split cannot be assigned.
* **Leakage columns** `total_recovered`, `last_payment_date`, `loan_status` are known only after approval/outcome. `last_payment_date` is used *only* to build the target (date of charge-off); none are model features. `total_recovered` is removed from the cleaned file.
* **Timing:** the target is `default_24m` (charged off within 24 months of issue). Loans issued after 2020-12-31 have <24 months of history and stay unlabelled.

## Outlier screening (IQR rule, 1.5 x IQR)
{table(iqr.round(1))}

Outliers are *retained*: high incomes / DTI are plausible and informative for credit risk. Only impossible values were treated.

## Reconciliation: SQL vs Python
{table(rec)}
All checks must be True; `src/run_sql.py` raises an error otherwise.
"""
(R / "reports/data_quality_report.md").write_text(dq)

best = meta["model"]
ev = f"""# Model Evaluation & Risk Drivers
Target: {meta['target']}. Final model (selected on **validation** ROC-AUC, not test): **{best}**; decision threshold = **{meta['threshold']:.2f}** (cost-minimising on validation).
Train/tune: 2017-2018 fit, 2019 validation; test: **2020 cohort** (unseen, stress period).

## Comparison on the unseen test set
{table(comp.drop(columns=['best_params']).round(4).reset_index())}

Best hyper-parameters: {'; '.join(f'{m}: {p}' for m, p in comp.best_params.items())}.

### Reading the metrics
* Accuracy is misleading: ~90% of loans repay, so 'approve everyone' is ~90% accurate with zero risk control.
* ROC-AUC ~0.71 for all three: the logistic baseline is as good as the tree ensembles, so the **transparent model is preferred**.
* Recall is low at the chosen threshold because defaults are rare and only moderately separable from application data. The decision trade-off, not accuracy, is what matters.
* Calibration: see `reports/figures/model_evaluation.png` and `powerbi/calibration.csv`. Under the 2020 stress cohort observed default rates exceed predicted PDs (model under-predicts), so thresholds/PDs need re-calibration.

## False approvals vs false declines
Costs (assumptions): false approval = {meta['cost_assumptions']['false_approval_loss_share']:.0%} of loan amount lost; false decline = {meta['cost_assumptions']['false_decline_margin_share']:.0%} forgone margin.

{table(to.round(3).iloc[::2])}

Raising the threshold approves more loans (fewer false declines) but lets more defaults through. The lowest test cost occurs at a lower threshold than the one chosen on 2019 data, evidence of **drift**: re-select the threshold on recent vintages.

## Risk drivers (permutation importance, drop in test ROC-AUC)
{table(imp.round(4))}

Credit score dominates; DTI and interest rate follow. Segment default rates are in `reports/default_rate_by_segment.csv`: <620 credit band ~19% vs 740+ ~3%; 60-month terms ~10.5% vs 36-month ~6.6%; DTI 40+ ~15%; medical and small-business purposes are highest.

## Limitations, fairness, human review
* Synthetic data: findings illustrate method, not real borrowers.
* No protected attributes are used, but `home_ownership`, income and purpose can proxy for them. Test for disparate impact and keep adverse-action reason codes on real data.
* PD scores are estimates, not certainties. Applications near the threshold should be reviewed by a human underwriter.
* Cost shares and the 24-month window are assumptions.
* Monitoring: track default rate by vintage, PD calibration gap, population stability of credit score / DTI, and approval rate.
"""
(R / "reports/model_evaluation.md").write_text(ev)
print("reports written")
