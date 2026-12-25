# Proposal compliance check

The submitted proposal PDF was inspected against the final project.

| Proposal requirement | Implementation evidence | Status |
| --- | --- | --- |
| Five crops: Aman, Boro, wheat, maize, potato | Fixed `CROPS`; BBS/BARC outputs | Complete |
| BBS area, production and yield t/ha | 2014–2025 official yearbook extraction | Complete with 5 flagged controls |
| BARC suitability | Five validated upazila zoning files | Complete |
| NASA POWER/BMD weather | Seven NASA POWER variables, 2013–2025 | Complete via NASA POWER |
| SoilGrids/SRDI soil | Six SoilGrids properties, 0–30 cm | Complete via SoilGrids |
| Seasonal rather than annual weather | BARC/AFACI crop-window aggregation | Complete; national windows |
| Recommendation classification | District BARC class 1–4 | Complete |
| Yield regression in t/ha | Strict one-step-ahead model | Complete |
| Logistic, tree, RF, SVM, boosting comparison | Grouped recommendation experiment | Complete |
| Linear, tree, RF, boosting, XGBoost comparison | Rolling yield experiment | Complete |
| Chronological validation | Expanding window, locked 2024, external 2025 | Complete |
| Weather-only vs combined RQ3 | Two diagnostic observed-weather hindcasts | Complete with interpretation limit |
| Global and local SHAP | Locked-test CSV and PNG outputs | Complete |
| Integrated prototype | Professional Streamlit dashboard | Complete |
| National five-crop outlook | 320 district predictions aggregated by latest-area scenario | Complete as research scenario |
| Confidence/uncertainty | Uncalibrated class probability + conformal yield interval | Complete, honestly labelled |

## Necessary methodological revisions

The proposal implied that current-season weather could enter yield forecasting.
That would leak future information for a pre-season forecast. The final project
therefore uses a strict ex-ante primary forecast and presents observed-weather
models only as retrospective hindcasts or user-defined scenarios. The proposal also
allowed median/interpolation handling; no official crop observation is imputed
because structural zeros and missingness should not be presented as real records.

## Overall finding

The project materially satisfies the proposal and improves its scientific validity.
The unresolved items affect operational deployment and the strength of claims, not
the reproducibility of the submitted academic prototype.
