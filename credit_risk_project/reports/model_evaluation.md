# Model Evaluation & Risk Drivers
Target: default_24m: charged off within 24 months of issue. Final model (selected on **validation** ROC-AUC, not test): **Logistic Regression**; decision threshold = **0.18** (cost-minimising on validation).
Train/tune: 2017-2018 fit, 2019 validation; test: **2020 cohort** (unseen, stress period).

## Comparison on the unseen test set
| model               |   threshold |   ROC_AUC |   PR_AUC |   Brier |   Precision |   Recall |     F1 |   TP |   FP_false_decline |   FN_false_approval |   TN |   Expected_cost |   val_ROC_AUC |
|:--------------------|------------:|----------:|---------:|--------:|------------:|---------:|-------:|-----:|-------------------:|--------------------:|-----:|----------------:|--------------:|
| Logistic Regression |        0.18 |    0.7081 |   0.2203 |  0.0839 |      0.2904 |   0.1853 | 0.2262 |   88 |                215 |                 387 | 4160 |     3.93863e+06 |        0.6979 |
| Decision Tree       |        0.15 |    0.6849 |   0.1846 |  0.0851 |      0.2435 |   0.2758 | 0.2586 |  131 |                407 |                 344 | 3968 |     3.83286e+06 |        0.6707 |
| Random Forest       |        0.15 |    0.7096 |   0.2124 |  0.0846 |      0.2701 |   0.2126 | 0.2379 |  101 |                273 |                 374 | 4102 |     3.91168e+06 |        0.6934 |

Best hyper-parameters: Logistic Regression: {"C": 0.1}; Decision Tree: {"max_depth": 4, "min_samples_leaf": 150}; Random Forest: {"n_estimators": 250, "max_depth": 6, "min_samples_leaf": 30}.

### Reading the metrics
* Accuracy is misleading: ~90% of loans repay, so 'approve everyone' is ~90% accurate with zero risk control.
* ROC-AUC ~0.71 for all three: the logistic baseline is as good as the tree ensembles, so the **transparent model is preferred**.
* Recall is low at the chosen threshold because defaults are rare and only moderately separable from application data. The decision trade-off, not accuracy, is what matters.
* Calibration: see `reports/figures/model_evaluation.png` and `powerbi/calibration.csv`. Under the 2020 stress cohort observed default rates exceed predicted PDs (model under-predicts), so thresholds/PDs need re-calibration.

## False approvals vs false declines
Costs (assumptions): false approval = 50% of loan amount lost; false decline = 10% forgone margin.

|   threshold |   approval_rate |   default_rate_among_approved |   recall_defaults_caught |   precision |   false_approvals |   false_declines |   expected_cost |
|------------:|----------------:|------------------------------:|-------------------------:|------------:|------------------:|-----------------:|----------------:|
|        0.05 |           0.442 |                         0.046 |                    0.794 |       0.139 |                98 |             2329 |     5.03283e+06 |
|        0.1  |           0.774 |                         0.065 |                    0.486 |       0.21  |               244 |              867 |     3.78994e+06 |
|        0.15 |           0.903 |                         0.08  |                    0.267 |       0.269 |               348 |              345 |     3.7761e+06  |
|        0.2  |           0.953 |                         0.088 |                    0.145 |       0.301 |               406 |              160 |     4.01713e+06 |
|        0.25 |           0.976 |                         0.092 |                    0.08  |       0.325 |               437 |               79 |     4.16363e+06 |
|        0.3  |           0.99  |                         0.095 |                    0.04  |       0.372 |               456 |               32 |     4.24003e+06 |
|        0.35 |           0.995 |                         0.096 |                    0.019 |       0.391 |               466 |               14 |     4.31978e+06 |
|        0.4  |           0.998 |                         0.097 |                    0.01  |       0.454 |               470 |                6 |     4.34905e+06 |
|        0.45 |           0.999 |                         0.098 |                    0.004 |       0.5   |               473 |                2 |     4.38193e+06 |
|        0.5  |           1     |                         0.098 |                    0.004 |       1     |               473 |                0 |     4.37765e+06 |
|        0.55 |           1     |                         0.098 |                    0     |       0     |               475 |                0 |     4.39035e+06 |
|        0.6  |           1     |                         0.098 |                    0     |       0     |               475 |                0 |     4.39035e+06 |

Raising the threshold approves more loans (fewer false declines) but lets more defaults through. The lowest test cost occurs at a lower threshold than the one chosen on 2019 data, evidence of **drift**: re-select the threshold on recent vintages.

## Risk drivers (permutation importance, drop in test ROC-AUC)
| feature                 |   auc_drop |
|:------------------------|-----------:|
| credit_score            |     0.0756 |
| dti                     |     0.0171 |
| interest_rate           |     0.0164 |
| purpose                 |     0.007  |
| employment_length_years |     0.0055 |
| loan_to_income          |     0.0054 |
| term_months             |     0.0044 |
| annual_income           |     0.0008 |
| credit_history_years    |     0.0006 |
| loan_amount             |    -0.0003 |
| home_ownership          |    -0.0004 |

Credit score dominates; DTI and interest rate follow. Segment default rates are in `reports/default_rate_by_segment.csv`: <620 credit band ~19% vs 740+ ~3%; 60-month terms ~10.5% vs 36-month ~6.6%; DTI 40+ ~15%; medical and small-business purposes are highest.

## Limitations, fairness, human review
* Synthetic data: findings illustrate method, not real borrowers.
* No protected attributes are used, but `home_ownership`, income and purpose can proxy for them. Test for disparate impact and keep adverse-action reason codes on real data.
* PD scores are estimates, not certainties. Applications near the threshold should be reviewed by a human underwriter.
* Cost shares and the 24-month window are assumptions.
* Monitoring: track default rate by vintage, PD calibration gap, population stability of credit score / DTI, and approval rate.
