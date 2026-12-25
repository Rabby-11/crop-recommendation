# Prioritized unresolved work

## Before stronger academic claims

1. Independently transcribe the five BBS REVIEW tables: 2019 potato, 2022 wheat,
   2023 maize, 2024 maize and 2025 wheat.
2. Obtain district-specific or agro-ecological-zone crop calendars; current windows
   are national generalized BARC/AFACI periods.
3. Calibrate recommendation probabilities on additional held-out districts and add
   expert agronomic validation of the aggregated labels.
4. Reproduce the district centroid generation from an archived boundary dataset.
5. Extend the 12-year comparable panel as new BBS yearbooks become available.

## Before an operational forecast service

1. Register an exact forecast issue date and archive only predictors available then.
2. Integrate genuine seasonal forecasts with their own hindcast archive; observed
   target-season NASA POWER values are not future forecasts.
3. Develop and validate a separate cultivated-area forecast if national production
   forecasts are required.
4. Run prospective field/district validation and publish crop-specific acceptance thresholds.
5. Add drift monitoring, retraining rules, audit logs, access control, security
   testing, model approval, incident response and accountable human review.

## Important non-blockers for this submission

- AgriClimateBD is not required by the proposal when primary BBS, BARC, NASA POWER
  and SoilGrids sources are used directly; it remains excluded, not silently mixed.
- SRDI and BMD were optional alternatives in the proposal and are not claimed as
  sources in the canonical model.
- Structural zero-area records are legitimate source observations. They remain in
  the panel and are not imputed into artificial yields.
