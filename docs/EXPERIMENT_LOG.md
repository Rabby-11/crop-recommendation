# Experiment log

The machine-readable record is `results/research_v2/experiment_log.json`. It stores
timestamps, seed, package versions, input hashes, row counts and selected metrics.

## Registered design

- Fixed seed: 42.
- Recommendation: five-fold `StratifiedGroupKFold` on training districts; 13
  districts locked before model selection.
- Yield: expanding-window validation for selection; 2024 locked test; 2025 external check.
- Feature modes: strict ex-ante, observed-weather-only hindcast and combined hindcast.
- Selection metrics: macro-F1 for classification and mean RMSE for regression.
- Evaluation artifacts are fit only on pre-test data; deployment artifacts are
  refit on all usable records after evaluation.

## Candidate families

- Recommendation: baseline, logistic regression, decision tree, random forest,
  extra trees, gradient boosting and support vector machine.
- Yield: crop-mean/previous-yield baselines, linear/Ridge regression, decision tree,
  random forest, extra trees, gradient boosting, histogram gradient boosting and XGBoost.

## Final run

- Completed: 8 October 2026.
- Runtime on reference environment: 537.85 seconds.
- Recommendation winner: Random Forest.
- Strict ex-ante winner: Extra Trees.
- Weather-only winner: Random Forest.
- Combined hindcast winner: Extra Trees.
- SHAP: completed for 78 recommendation and 314 strict-yield locked records.

Exact fold scores are in the CSV files; this document does not replace them.
