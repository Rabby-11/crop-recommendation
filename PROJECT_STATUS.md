# Project status — final audited research build

## Completed and verified

- Five proposal crops preserved: Aman rice, Boro rice, wheat, maize and potato.
- Full modern panel assembled: 2014–2025 × 64 districts × five crops = 3,840 rows.
- Nine official BBS yearbook PDFs archived and extracted with hashes, table names,
  PDF pages, original units and national-total controls.
- NASA POWER daily data archived for 2013–2025 with temperature, humidity,
  precipitation, solar radiation and wind; crop-window aggregates are complete.
- SoilGrids and BARC source archives, request manifests, hashes and validation files included.
- Strict forecast prevents leakage; diagnostic weather-only and combined hindcasts answer RQ3.
- Grouped spatial validation for recommendation; rolling-origin selection, locked
  2024 test and untouched 2025 confirmation for yield.
- Baselines plus logistic/linear, decision tree, random forest, extra trees,
  gradient boosting, SVM/XGBoost where appropriate.
- Crop-level and overall metrics, bootstrap confidence intervals, conformal
  intervals, national weighted summaries, sensitivity tests and SHAP explanations.
- Separate evaluation and all-data deployment artifacts.
- Professional Streamlit app, 2026 national research scenario and 17 passing automated tests.

## Current evidence

- Recommendation: Random Forest; unseen-district accuracy 0.462, balanced accuracy
  0.307, macro-F1 0.305. Performance is modest and probabilities are uncalibrated.
- Strict ex-ante yield, Extra Trees: 2024 MAE 0.521, RMSE 1.135 t/ha, R² 0.972;
  2025 MAE 0.710, RMSE 1.234 t/ha, R² 0.970.
- Combined observed-weather hindcast: 2024 RMSE 1.133 and 2025 RMSE 1.192 t/ha.
- Weather-only hindcast: 2024 RMSE 2.185 and 2025 RMSE 2.092 t/ha.
- BBS reconciliation: 55 PASS, five REVIEW out of 60 crop-year tables.

## Decision

Ready for academic submission and demonstration. Not government-deployment-ready;
see `docs/UNRESOLVED_WORK.md` for the specific remaining work.
