# Results and discussion

## Crop recommendation

Random Forest had the highest grouped-CV macro-F1 (0.484). On 13 locked unseen
districts it achieved accuracy 0.462, balanced accuracy 0.307 and macro-F1 0.305.
This is a modest spatial generalization result; it does not justify strong farm-level
recommendations. Class probabilities are explicitly labelled uncalibrated.

## Strict one-step-ahead yield forecasting

Extra Trees achieved the best expanding-window mean RMSE (1.093 t/ha), compared
with previous-yield baseline 2.331 and crop-mean baseline 2.578 t/ha. On the locked
2024 test (314 usable rows), MAE was 0.521, RMSE 1.135 t/ha, R² 0.972 and MAPE
8.24%. The empirical 90% interval covered 91.4% with mean width 2.658 t/ha.

On untouched 2025 data (313 usable rows), MAE was 0.710, RMSE 1.234 t/ha, R²
0.970 and coverage 83.1%. The under-coverage and negative bias (-0.404 t/ha)
indicate temporal shift.

## Crop-level error

Potato was hardest in 2024 (MAE 1.483; RMSE 2.242 t/ha; interval coverage 65.6%).
Maize was hardest in 2025 (MAE 1.555; RMSE 2.074 t/ha; within-crop R² -0.258;
coverage 56.3%). High overall R² is driven partly by large between-crop yield
differences and must not hide these weaker crop-specific results.

## RQ3: weather alone versus combined information

Observed-weather-only Random Forest RMSE was 2.185 in 2024 and 2.092 t/ha in
2025. Combined Extra Trees RMSE was 1.133 and 1.192 t/ha. Combined inputs clearly
outperformed weather alone. However, combined weather improved the strict ex-ante
model only marginally (1.135→1.133 in 2024; 1.234→1.192 in 2025). This result is
associational and constrained by 12 years, national crop windows and static soil.

## Explainability

SHAP indicates longitude, pH, crop, division, nitrogen and latitude are prominent
recommendation-model features. For strict yield, crop, previous yield, season, year
and division are prominent. SHAP explains the fitted model, not causal agronomy.
Exact global and local values are saved in `results/research_v2/`.

## Conclusion

The integrated framework satisfies the proposal as an academic prototype: real
source archives, reproducible preparation, model comparisons, temporal testing,
uncertainty, explanations and an app are present. The modest recommendation result,
crop-specific yield failures, five source discrepancies and absence of prospective
validation prevent any claim of government-production readiness.
