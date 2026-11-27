# Data-Quality Report
Source: `data/raw/loans_raw.csv` (synthetic, anonymised). Rules are implemented in `src/credit_risk.py::validate_and_clean`.

## Cleaning log
| step                                          |   records | action                                              |
|:----------------------------------------------|----------:|:----------------------------------------------------|
| Raw rows                                      |     24240 | loaded                                              |
| Inconsistent 'purpose' labels                 |       402 | trim / lower-case / underscore, mapped to canonical |
| Inconsistent 'loan_status' labels             |       153 | trim / lower-case / underscore, mapped to canonical |
| Inconsistent 'home_ownership' labels          |         0 | trim / lower-case / underscore, mapped to canonical |
| Exact duplicate rows                          |       240 | dropped                                             |
| Duplicate loan_id (non-exact)                 |         0 | dropped                                             |
| Invalid issue_date                            |        30 | dropped (cannot assign vintage)                     |
| Impossible dti                                |        40 | set to NaN (imputed inside the model pipeline)      |
| Impossible annual_income                      |        25 | set to NaN (imputed inside the model pipeline)      |
| Impossible credit_score                       |        20 | set to NaN (imputed inside the model pipeline)      |
| Missing annual_income (after rules)           |       384 | flag column added; median-imputed on train only     |
| Missing credit_history_years (after rules)    |       240 | flag column added; median-imputed on train only     |
| Missing employment_length_years (after rules) |      1199 | flag column added; median-imputed on train only     |
| Missing dti (after rules)                     |        40 | flag column added; median-imputed on train only     |
| Missing credit_score (after rules)            |        20 | flag column added; median-imputed on train only     |
| Clean rows                                    |     23970 | final                                               |

## Decisions
* **Invalid values are set to missing, not deleted**, so no valid information is lost; they are median-imputed *inside the modelling pipeline using training data only* (prevents leakage). `*_missing` flag columns are kept.
* **Records with unparseable `issue_date` are dropped** because vintage and the time-aware split cannot be assigned.
* **Leakage columns** `total_recovered`, `last_payment_date`, `loan_status` are known only after approval/outcome. `last_payment_date` is used *only* to build the target (date of charge-off); none are model features. `total_recovered` is removed from the cleaned file.
* **Timing:** the target is `default_24m` (charged off within 24 months of issue). Loans issued after 2020-12-31 have <24 months of history and stay unlabelled.

## Outlier screening (IQR rule, 1.5 x IQR)
| variable      |      Q1 |   Median |      Q3 |     IQR |   lower_fence |   upper_fence |   n_outliers |   pct_outliers |
|:--------------|--------:|---------:|--------:|--------:|--------------:|--------------:|-------------:|---------------:|
| loan_amount   |  9000   |  14800   | 23100   | 14100   |      -12150   |       44250   |            0 |            0   |
| annual_income | 42600   |  59400   | 83800   | 41200   |      -19200   |      145600   |          891 |            3.8 |
| dti           |    11.3 |     16.5 |    23.1 |    11.7 |          -6.3 |          40.7 |          515 |            2.2 |
| interest_rate |     7   |      9.1 |    11.2 |     4.1 |           0.8 |          17.4 |           79 |            0.3 |
| credit_score  |   657   |    694   |   732   |    75   |         544.5 |         844.5 |          151 |            0.6 |

Outliers are *retained*: high incomes / DTI are plausible and informative for credit risk. Only impossible values were treated.

## Reconciliation: SQL vs Python
| check                           |       sql_value |    python_value | match   |
|:--------------------------------|----------------:|----------------:|:--------|
| total loans                     | 23970           | 23970           | True    |
| total exposure                  |     4.11473e+08 |     4.11473e+08 | True    |
| labelled loans                  | 19303           | 19303           | True    |
| defaults                        |  1495           |  1495           | True    |
| purpose loans (all match)       | 23970           | 23970           | True    |
| purpose exposure by group match |     1           |     1           | True    |
All checks must be True; `src/run_sql.py` raises an error otherwise.
