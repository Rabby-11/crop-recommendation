# Research audit

## Verified findings

- The proposal defines two distinct targets: BARC-derived suitability class and
  BBS yield in tonnes/hectare. The implementation keeps them separate.
- The canonical BBS panel has every expected district–crop–year key for 2014–2025:
  3,840 rows. Of these, 3,718 pass the positive-area and plausible-yield rules.
- Nine official yearbooks are registered by SHA-256. All 60 crop-year tables have
  64 district rows and printed-national reconciliation records.
- Fifty-five controls agree within 0.5%. Five are retained but explicitly marked
  REVIEW: 2019 potato, 2022 wheat, 2023 maize, 2024 maize and 2025 wheat.
- NASA POWER has 303,872 rows (64 × 4,748 days), seven requested parameters, zero
  duplicate district-dates, zero missing values and valid temperature ordering.
- Seasonal aggregation uses documented national BARC/AFACI windows and covers all
  district/crop/season/year keys needed by the model.
- SoilGrids source requests, GeoTIFF hashes, native unit conversions and Q05/Q50/Q95
  uncertainty statistics are archived. These are centroid-cell model estimates.
- Strict ex-ante predictors exclude target-season weather, current area,
  production and derived yield. Previous yield is shifted within district/crop.
- Model selection is separated from the locked 2024 and external 2025 evaluations.
- SHAP global and local outputs exist for locked recommendation and yield records.

## Weaknesses found and corrected

- The earlier project used incomplete weather variables and did not integrate
  crop-window weather. Solar radiation, wind and rain-free days are now included.
- Earlier evidence did not archive every BBS year used. Official 2015, 2017 and
  2020 books were added and extracted reproducibly.
- Historical district spellings and a single PDF extraction artefact (`331` for
  district 31, Netrokona) are handled by narrow documented normalization rules.
- An intermediate merge left geography empty after BBS replacement. The pipeline
  now reattaches canonical geography and fails if any field is missing.
- Random row splitting is not used for yield forecasting. Recommendation testing
  is on completely unseen districts.
- Evaluation and deployment models are now separate so locked metrics are not
  incorrectly attributed to an all-data refit.

## Assumptions and missing evidence

- BARC calendars are national generalized windows, not district-specific phenology.
- Recommendation labels are district aggregates of upazila zoning and are not
  independent farm or expert observations.
- SoilGrids and NASA POWER values are gridded/centroid estimates, not laboratory
  soil samples or 64 independent weather stations.
- AgriClimateBD is not used in the canonical models because its complete source
  package and row-level data dictionary were not archived.
- No prospective field trial, independent agronomist validation, monitoring,
  security review or government governance approval has occurred.

## Audit conclusion

The evidence supports an undergraduate retrospective decision-support study and a
professional demonstration. It does not support claims of farm-level accuracy,
causality or readiness for official government deployment.
