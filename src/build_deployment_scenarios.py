"""Build explicitly labelled 2026 district and national deployment scenarios."""

from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd

from .settings import (ARTIFACT_DIR, PROCESSED_DIR, RESULT_DIR,
                       YIELD_EX_ANTE_FEATURES)


def run():
    data = pd.read_csv(PROCESSED_DIR / "yield_canonical.csv")
    model = joblib.load(ARTIFACT_DIR / "yield_ex_ante_deployment_model.joblib")
    metadata = json.loads((ARTIFACT_DIR / "yield_metadata.json").read_text(encoding="utf-8"))
    half_width = float(metadata["feature_modes"]["ex_ante"]["conformal_interval"]["half_width_t_ha"])
    forecast_year = int(data["harvest_year"].max()) + 1
    records = []
    model_rows = []
    for (district_key, crop), structural in data.groupby(["district_key", "crop"], sort=True):
        structural = structural.sort_values("harvest_year")
        usable = structural[structural["record_usable_research_v2"]].sort_values("harvest_year")
        row = structural.iloc[-1].copy()
        if usable.empty:
            previous_yield = np.nan
            previous_gap = np.nan
            previous_year = np.nan
        else:
            previous = usable.iloc[-1]
            previous_yield = float(previous["yield_t_ha"])
            previous_year = int(previous["harvest_year"])
            previous_gap = forecast_year - previous_year
        row["harvest_year"] = forecast_year
        row["previous_yield_t_ha"] = previous_yield
        row["previous_yield_gap_years"] = previous_gap
        area_scenario = max(0.0, float(structural.iloc[-1]["area_ha"]))
        model_rows.append(row[YIELD_EX_ANTE_FEATURES].to_dict())
        records.append({
            "forecast_year": forecast_year,
            "district": row["district"],
            "district_key": district_key,
            "division": row["division"],
            "crop": crop,
            "previous_usable_year": previous_year,
            "previous_yield_t_ha": previous_yield,
            "area_scenario_ha": area_scenario,
            "scenario_status": "deployment_model_and_latest_observed_area_scenario_not_official_forecast",
        })
    district = pd.DataFrame(records)
    predictions = np.maximum(
        0.0, model.predict(pd.DataFrame(model_rows)[YIELD_EX_ANTE_FEATURES])
    )
    district["forecast_yield_t_ha"] = predictions
    district["lower_90_t_ha"] = np.maximum(0.0, predictions - half_width)
    district["upper_90_t_ha"] = predictions + half_width
    district["production_scenario_t"] = predictions * district["area_scenario_ha"]
    district["lower_production_scenario_t"] = district["lower_90_t_ha"] * district["area_scenario_ha"]
    district["upper_production_scenario_t"] = district["upper_90_t_ha"] * district["area_scenario_ha"]
    if len(district) != 64 * 5 or not np.isfinite(district["forecast_yield_t_ha"]).all():
        raise ValueError("National scenario does not cover all 64 districts and five crops")
    national = district.groupby(["forecast_year", "crop"], as_index=False).agg(
        districts=("district_key", "nunique"),
        area_scenario_ha=("area_scenario_ha", "sum"),
        production_scenario_t=("production_scenario_t", "sum"),
        lower_production_scenario_t=("lower_production_scenario_t", "sum"),
        upper_production_scenario_t=("upper_production_scenario_t", "sum"),
    )
    national["area_weighted_yield_scenario_t_ha"] = (
        national["production_scenario_t"] / national["area_scenario_ha"]
    )
    national["scenario_status"] = (
        "strict_deployment_model_x_latest_observed_area; research_scenario_not_official_forecast"
    )
    district.to_csv(RESULT_DIR / "district_2026_deployment_scenario.csv", index=False)
    national.to_csv(RESULT_DIR / "national_2026_deployment_scenario.csv", index=False)
    return {"forecast_year": forecast_year, "district_rows": len(district), "national_rows": len(national)}


if __name__ == "__main__":
    print(run())
