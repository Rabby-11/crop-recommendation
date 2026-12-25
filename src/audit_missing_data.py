"""Generate submission-facing completeness evidence without inventing missing records."""

from pathlib import Path

import pandas as pd

from .settings import CROPS, PROCESSED_DIR, RESULT_DIR

DOCS = Path(__file__).resolve().parents[1] / "docs"
# 2012 and 2013 yearbooks use a regional geography that is not directly comparable
# with the 64-district panel. The consistent district panel begins in this project at 2014.
EXPECTED_YEARS = list(range(2014, 2026))


def run():
    data = pd.read_csv(PROCESSED_DIR / "yield_canonical.csv")
    usable = data[data["record_usable_research_v2"]].copy()
    records = []
    for year in EXPECTED_YEARS:
        for crop in CROPS:
            rows = data[(data.harvest_year == year) & (data.crop == crop)]
            good = rows[rows.record_usable_research_v2]
            if rows.empty:
                status = "MISSING"
            elif len(good) == 64:
                status = "COMPLETE_USABLE"
            elif len(rows) == 64:
                status = "COMPLETE_COVERAGE_SOME_ZERO_OR_INVALID"
            elif len(good) > 0:
                status = "PARTIAL_OR_INVALID"
            else:
                status = "PRESENT_NOT_USABLE"
            records.append({
                "harvest_year": year,
                "crop": crop,
                "expected_district_rows": 64,
                "rows_present": len(rows),
                "rows_usable": len(good),
                "rows_invalid": len(rows) - len(good),
                "districts_present": rows.district_key.nunique(),
                "source": " | ".join(sorted(rows.agriculture_source.dropna().unique())),
                "status": status,
            })
    gaps = pd.DataFrame(records)
    gaps.to_csv(RESULT_DIR / "data_gap_registry.csv", index=False)
    coverage = gaps.pivot(index="harvest_year", columns="crop", values="status")
    coverage.to_csv(RESULT_DIR / "crop_year_coverage_matrix.csv")

    invalid = data[~data.record_usable_research_v2][[
        "harvest_year", "district", "crop", "area_ha", "production_tonnes",
        "reported_yield_t_ha", "yield_reconciliation_status", "agriculture_source",
    ]].copy()
    invalid.to_csv(RESULT_DIR / "unusable_yield_records.csv", index=False)

    expected = len(EXPECTED_YEARS) * len(CROPS) * 64
    complete_cells = int((gaps.status == "COMPLETE_USABLE").sum())
    missing_cells = int((gaps.status == "MISSING").sum())
    report = f"""# Data completeness report

Generated directly from `data/processed/yield_canonical.csv`.

## Scope used for this audit

The consistent analytical unit is the current 64-district panel. The supplied 2012
and 2013 yearbooks report older regional tables and are retained as source documents
but excluded from district-model training. The comparable target period is 2014–2025.

Expected panel under the maximum target: {len(EXPECTED_YEARS)} years × 5 crops × 64
districts = **{expected:,} district-crop-year rows**.

## Verified contents of the supplied project

- Raw/canonical rows present: **{len(data):,}**.
- Usable yield rows: **{len(usable):,}**.
- Unusable rows: **{len(invalid):,}**.
- Complete usable crop-year cells: **{complete_cells} of {len(EXPECTED_YEARS) * len(CROPS)}**.
- Entirely missing crop-year cells: **{missing_cells}**.
- Present years: {', '.join(map(str, sorted(data.harvest_year.unique())))}.
- The 2022 external compilation has no potato and contains two maize seasons.

## Missing information that must be recovered from primary sources

1. Original NASA POWER request parameters and response files for every district,
   date window and weather variable.
2. SoilGrids query coordinates, depth, property, statistic, unit conversion and
   uncertainty interval for every district.
3. BARC crop-zoning download files, version/date, legend and area units.
4. A defensible crop calendar defining planting, growing and harvest windows by crop;
   Rabi/Kharif are agricultural cropping seasons, not Bangladesh's six climatic
   seasons.

## Files supporting the audit

- `results/research_v2/data_gap_registry.csv`: every candidate year–crop cell.
- `results/research_v2/crop_year_coverage_matrix.csv`: compact coverage matrix.
- `results/research_v2/unusable_yield_records.csv`: all rows rejected by research v2.
- `data/processed/variable_dictionary.csv`: variable definitions and attributed source.

## Submission rule

Do not fill missing official observations with interpolation, averages or model
predictions and then label them as real data. A professor-ready submission should
include the verified subset, the gap register, source citations and a limitations
statement. Imputation may be used only as a documented sensitivity experiment and
must carry an `is_imputed` flag.
"""
    (DOCS / "DATA_COMPLETENESS_REPORT.md").write_text(report, encoding="utf-8")
    return {"rows": len(data), "usable": len(usable), "unusable": len(invalid),
            "complete_cells": complete_cells, "missing_cells": missing_cells}


if __name__ == "__main__":
    print(run())
