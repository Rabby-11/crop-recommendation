# Reproducible Research Results

This file is generated from `results/research_v2/experiment_log.json` and the saved crop-level evaluation output.

## Dataset audit

- Recommendation rows: 384
- Usable yield rows: 3718 of 3840
- Districts: 64
- Crops: 5
- Harvest years: 2014–2025

## Crop recommendation

Best model: **Random forest**

- Locked unseen-district accuracy: 0.462
- Balanced accuracy: 0.307
- Macro F1: 0.305

The holdout contains 13 districts excluded from model selection. The target is an area-weighted district aggregation of BARC upazila classes, not a farm-level recommendation.

## Yield forecasting

Best strict ex-ante model: **Extra trees**

### Locked 2024 test

- MAE: 0.521 t/ha
- RMSE: 1.135 t/ha
- R²: 0.972
- 90% interval coverage: 91.4%

### Untouched 2025 temporal confirmation

- MAE: 0.710 t/ha
- RMSE: 1.234 t/ha
- R²: 0.970
- 90% interval coverage: 83.1%

The strict ex-ante model excludes current-season production, area, derived yield and observed target-season weather. Crop-level results must be reviewed because aggregate R² hides weaker performance for some crops.

## RQ3: weather alone versus combined information

These are retrospective hindcasts because they use observed target-season weather.

- Weather-only locked 2024 RMSE: 2.185 t/ha
- Combined locked 2024 RMSE: 1.133 t/ha
- Strict ex-ante locked 2024 RMSE: 1.135 t/ha
- Weather-only external 2025 RMSE: 2.092 t/ha
- Combined external 2025 RMSE: 1.192 t/ha
- Strict ex-ante external 2025 RMSE: 1.234 t/ha

Combined features substantially outperform weather alone, but adding observed weather only marginally improves the strict historical/soil model. This does not show that weather is unimportant; the 12-year sample, static soil support and national calendar windows limit attribution.

## Explainability

Global and row-level SHAP outputs are saved for the locked recommendation and strict yield test records. SHAP describes model associations, not causal effects.

## Per-crop yield error

| evaluation | crop | rows | mae | rmse | r2 | mape | bias | coverage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ex_ante_locked_test | aman_rice | 64 | 0.200 | 0.225 | 0.781 | 0.073 | -0.196 | 1.000 |
| ex_ante_locked_test | boro_rice | 64 | 0.102 | 0.134 | 0.910 | 0.024 | -0.051 | 1.000 |
| ex_ante_locked_test | maize | 64 | 0.509 | 1.054 | 0.745 | 0.145 | -0.036 | 0.922 |
| ex_ante_locked_test | potato | 64 | 1.483 | 2.242 | 0.777 | 0.080 | 0.323 | 0.656 |
| ex_ante_locked_test | wheat | 58 | 0.288 | 0.355 | 0.602 | 0.091 | -0.141 | 1.000 |
| ex_ante_external | aman_rice | 64 | 0.175 | 0.228 | 0.805 | 0.060 | -0.108 | 1.000 |
| ex_ante_external | boro_rice | 64 | 0.220 | 0.335 | 0.004 | 0.051 | -0.105 | 0.984 |
| ex_ante_external | maize | 64 | 1.555 | 2.074 | -0.258 | 0.170 | -1.463 | 0.562 |
| ex_ante_external | potato | 64 | 1.154 | 1.641 | 0.875 | 0.058 | -0.457 | 0.688 |
| ex_ante_external | wheat | 57 | 0.413 | 0.566 | 0.125 | 0.151 | 0.180 | 0.930 |
| weather_only_hindcast_locked_test | aman_rice | 64 | 0.409 | 0.499 | -0.076 | 0.153 | -0.297 | 1.000 |
| weather_only_hindcast_locked_test | boro_rice | 64 | 0.285 | 0.403 | 0.183 | 0.072 | 0.011 | 1.000 |
| weather_only_hindcast_locked_test | maize | 64 | 1.290 | 1.685 | 0.347 | 0.269 | -0.146 | 0.969 |
| weather_only_hindcast_locked_test | potato | 64 | 3.578 | 4.461 | 0.117 | 0.192 | -0.447 | 0.609 |
| weather_only_hindcast_locked_test | wheat | 58 | 0.414 | 0.536 | 0.090 | 0.125 | -0.262 | 1.000 |
| weather_only_hindcast_external | aman_rice | 64 | 0.392 | 0.468 | 0.183 | 0.147 | -0.189 | 1.000 |
| weather_only_hindcast_external | boro_rice | 64 | 0.312 | 0.390 | -0.347 | 0.071 | -0.201 | 1.000 |
| weather_only_hindcast_external | maize | 64 | 1.766 | 2.224 | -0.446 | 0.188 | -1.621 | 0.906 |
| weather_only_hindcast_external | potato | 64 | 3.257 | 3.978 | 0.263 | 0.166 | -0.809 | 0.594 |
| weather_only_hindcast_external | wheat | 57 | 0.443 | 0.549 | 0.177 | 0.145 | -0.058 | 1.000 |
| combined_hindcast_locked_test | aman_rice | 64 | 0.204 | 0.227 | 0.778 | 0.074 | -0.202 | 1.000 |
| combined_hindcast_locked_test | boro_rice | 64 | 0.109 | 0.141 | 0.900 | 0.026 | -0.053 | 1.000 |
| combined_hindcast_locked_test | maize | 64 | 0.508 | 1.098 | 0.723 | 0.150 | -0.057 | 0.922 |
| combined_hindcast_locked_test | potato | 64 | 1.467 | 2.215 | 0.782 | 0.079 | 0.243 | 0.641 |
| combined_hindcast_locked_test | wheat | 58 | 0.291 | 0.347 | 0.619 | 0.091 | -0.170 | 1.000 |
| combined_hindcast_external | aman_rice | 64 | 0.180 | 0.235 | 0.793 | 0.061 | -0.122 | 1.000 |
| combined_hindcast_external | boro_rice | 64 | 0.221 | 0.334 | 0.009 | 0.051 | -0.113 | 0.984 |
| combined_hindcast_external | maize | 64 | 1.492 | 2.020 | -0.192 | 0.163 | -1.417 | 0.641 |
| combined_hindcast_external | potato | 64 | 1.103 | 1.568 | 0.886 | 0.056 | -0.451 | 0.750 |
| combined_hindcast_external | wheat | 57 | 0.394 | 0.524 | 0.249 | 0.144 | 0.165 | 0.947 |

## Valid conclusion

The system is a reproducible academic decision-support prototype. It is not approved for government or farm operational decisions without field validation, governance, forecast-weather integration and resolution of the documented source discrepancies.