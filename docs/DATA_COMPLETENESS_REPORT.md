# Data completeness report

## Canonical analytical scope

The comparable modern panel is 2014–2025. Expected size is 12 years × five crops ×
64 districts = 3,840 district–crop–year rows.

- Rows present: 3,840 (100% structural coverage)
- Usable yield rows: 3,718
- Structural zero/invalid-area rows: 122, retained and flagged
- Crop-year cells with all 64 district rows: 60 of 60
- Entirely missing crop-year cells: 0
- BBS national controls: 55 PASS, five REVIEW
- Daily NASA POWER rows: 303,872; missing source values: 0
- Seasonal weather rows: 6,144; missing predictors: 0
- SoilGrids district coverage: 64 of 64
- BARC district coverage: 64 of 64 for all five crop files

The project contains all data required to reproduce its declared retrospective
study. “Complete” does not mean error-free or operationally sufficient: five BBS
source tables need independent review, national calendars are not district-specific,
and no future weather forecast or field observations are included.

## Evidence files

- `results/research_v2/data_gap_registry.csv`
- `results/research_v2/crop_year_coverage_matrix.csv`
- `results/research_v2/unusable_yield_records.csv`
- `data/raw/bbs_extracted/bbs_national_reconciliation.csv`
- `data/processed/dataset_manifest.json`
- `data/processed/variable_dictionary.csv`

Official missing/zero records are never filled and presented as observations.
