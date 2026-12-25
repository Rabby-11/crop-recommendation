import hashlib
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .settings import (CROP_ALIASES, CROPS, PROCESSED_DIR, RAW_DIR,
                       ensure_project_dirs)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


SOIL_FEATURES = [
    "soil_ph_h2o", "soil_nitrogen_g_kg", "soil_organic_carbon_g_kg",
    "sand_pct", "silt_pct", "clay_pct",
]

NASA_DAILY_FILE = (
    RAW_DIR / "nasa_power" /
    "bangladesh_64_districts_nasa_power_daily_2013_2025.csv"
)

# Windows digitized from the five supplied BARC/AFACI national crop calendars.
# They are national generalized windows and are not claimed to be district-level
# phenology. Cross-year Rabi windows use the year before ``harvest_year``.
CROP_CALENDAR_WINDOWS = [
    ("aman_rice", "Kharif 2", -0, 6, 1, 0, 12, 31),
    ("boro_rice", "Rabi", -1, 11, 1, 0, 5, 31),
    ("wheat", "Rabi", -1, 11, 1, 0, 3, 31),
    ("maize", "Rabi", -1, 10, 15, 0, 4, 30),
    ("maize", "Kharif 1", 0, 2, 15, 0, 6, 15),
    ("maize", "Rabi + Kharif", -1, 10, 15, 0, 6, 15),
    ("maize", "Rabi and Kharif combined", -1, 10, 15, 0, 6, 15),
    ("potato", "Rabi", -1, 11, 1, 0, 2, None),
]

WEATHER_COLUMNS = [
    "avg_temp_c", "max_temp_c", "min_temp_c", "avg_humidity_pct",
    "seasonal_rainfall_mm", "solar_kwh_m2_day", "wind_speed_m_s",
    "rain_free_days",
]


def _window_end(year, month, day):
    if day is not None:
        return pd.Timestamp(year=year, month=month, day=day)
    return pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(1)


def build_seasonal_weather():
    """Create complete district-crop-year weather using documented calendars."""
    if not NASA_DAILY_FILE.exists():
        raise FileNotFoundError(
            f"Missing audited NASA POWER daily archive: {NASA_DAILY_FILE}"
        )
    daily = pd.read_csv(NASA_DAILY_FILE, parse_dates=["date"])
    required = {
        "district_key", "date", "t2m_c", "t2m_min_c", "t2m_max_c",
        "relative_humidity_pct", "precipitation_mm_day",
        "solar_radiation_kwh_m2_day", "wind_speed_m_s",
    }
    missing = required.difference(daily.columns)
    if missing:
        raise ValueError(f"NASA POWER archive lacks columns: {sorted(missing)}")

    records = []
    for harvest_year in range(2014, 2026):
        for crop, season, start_offset, start_month, start_day, end_offset, end_month, end_day in CROP_CALENDAR_WINDOWS:
            start = pd.Timestamp(
                year=harvest_year + start_offset,
                month=start_month,
                day=start_day,
            )
            end = _window_end(harvest_year + end_offset, end_month, end_day)
            part = daily[daily["date"].between(start, end, inclusive="both")]
            grouped = part.groupby("district_key", as_index=False).agg(
                avg_temp_c=("t2m_c", "mean"),
                max_temp_c=("t2m_max_c", "max"),
                min_temp_c=("t2m_min_c", "min"),
                avg_humidity_pct=("relative_humidity_pct", "mean"),
                seasonal_rainfall_mm=("precipitation_mm_day", "sum"),
                solar_kwh_m2_day=("solar_radiation_kwh_m2_day", "mean"),
                wind_speed_m_s=("wind_speed_m_s", "mean"),
                weather_days_observed=("date", "nunique"),
            )
            rain_free = (
                part.assign(rain_free=part["precipitation_mm_day"].lt(1.0))
                .groupby("district_key", as_index=False)["rain_free"].sum()
                .rename(columns={"rain_free": "rain_free_days"})
            )
            grouped = grouped.merge(rain_free, on="district_key", validate="one_to_one")
            grouped["crop"] = crop
            grouped["season"] = season
            grouped["harvest_year"] = harvest_year
            grouped["weather_window_start"] = start.date().isoformat()
            grouped["weather_window_end"] = end.date().isoformat()
            records.append(grouped)

    seasonal = pd.concat(records, ignore_index=True)
    expected = 12 * len(CROP_CALENDAR_WINDOWS) * 64
    if len(seasonal) != expected or seasonal["district_key"].nunique() != 64:
        raise ValueError(
            f"Seasonal weather is incomplete: {len(seasonal)} rows, expected {expected}"
        )
    if seasonal[WEATHER_COLUMNS].isna().any().any():
        raise ValueError("Seasonal weather contains missing predictor values")
    seasonal["weather_source"] = (
        "NASA POWER daily point API; BARC/AFACI national crop-calendar window"
    )
    seasonal.to_csv(PROCESSED_DIR / "seasonal_weather_district_crop_year.csv", index=False)

    climatology = seasonal.groupby(
        ["district_key", "crop", "season"], as_index=False
    )[WEATHER_COLUMNS].mean()
    climatology["weather_source"] = (
        "NASA POWER 2014-2025 seasonal climatology; BARC/AFACI national window"
    )
    climatology.to_csv(PROCESSED_DIR / "seasonal_weather_climatology.csv", index=False)
    return seasonal, climatology


def classify_soil_texture(row):
    sand, silt, clay = float(row["sand_pct"]), float(row["silt_pct"]), float(row["clay_pct"])
    if clay >= 40 and silt < 40 and sand <= 45:
        return "clay"
    if clay >= 40 and silt >= 40:
        return "silty clay"
    if clay >= 35 and sand > 45:
        return "sandy clay"
    if 27 <= clay < 40 and 20 < sand <= 45:
        return "clay loam"
    if 27 <= clay < 40 and sand <= 20:
        return "silty clay loam"
    if 20 <= clay < 35 and sand > 45 and silt < 28:
        return "sandy clay loam"
    if 7 <= clay < 27 and 28 <= silt < 50 and sand <= 52:
        return "loam"
    if (50 <= silt < 80 and clay < 27) or (silt >= 80 and clay >= 12):
        return "silt loam"
    if silt >= 80 and clay < 12:
        return "silt"
    if sand >= 85 and clay < 10 and silt < 15:
        return "sand"
    if sand >= 70 and clay < 15 and silt < 30:
        return "loamy sand"
    return "sandy loam"


def load_soil_features():
    audited_path = RAW_DIR / "soilgrids_250m" / "bangladesh_64_districts_soilgrids_0_30cm.csv"
    if audited_path.exists():
        soil = pd.read_csv(audited_path)
        soil = soil[["district_key", *SOIL_FEATURES]].copy()
        soil["soil_texture"] = soil.apply(classify_soil_texture, axis=1)
        return soil
    return pd.read_csv(RAW_DIR / "district_soilgrids_0_5cm.csv")[
        ["district_key", *SOIL_FEATURES, "soil_texture"]
    ]


def build_recommendation_table(weather_climatology):
    source = pd.read_csv(RAW_DIR / "crop_recommendation_model_ready.csv")
    soil = load_soil_features()
    source = source.drop(columns=[*SOIL_FEATURES, "soil_texture"], errors="ignore")
    source = source.merge(soil, on="district_key", how="left", validate="many_to_one")
    source["crop"] = source["crop"].map(CROP_ALIASES)
    source = source[source["crop"].isin(CROPS)].copy()
    source["row_weight"] = source["total_area"].clip(lower=0)

    keys = ["district_key", "district", "division", "crop", "season"]
    feature_columns = [
        "longitude", "latitude", "soil_ph_h2o", "soil_nitrogen_g_kg",
        "soil_organic_carbon_g_kg", "sand_pct", "silt_pct", "clay_pct",
        "soil_texture",
    ]

    records = []
    for group_key, group in source.groupby(keys, dropna=False):
        record = dict(zip(keys, group_key))
        for column in feature_columns:
            record[column] = group[column].iloc[0]
        class_area = {
            class_id: float(group.loc[group["zone_class"] == class_id, "row_weight"].sum())
            for class_id in (1, 2, 3, 4)
        }
        if sum(class_area.values()) <= 0:
            class_area = {
                class_id: float((group["zone_class"] == class_id).sum())
                for class_id in (1, 2, 3, 4)
            }
        record["recommendation_label"] = min(
            class_area, key=lambda class_id: (-class_area[class_id], class_id)
        )
        record["source_upazila_rows"] = int(len(group))
        record["barc_total_area"] = float(group["total_area"].sum())
        for class_id, area in class_area.items():
            record[f"barc_class_{class_id}_area"] = area
        denominator = sum(class_area.values())
        record["dominant_class_share"] = (
            max(class_area.values()) / denominator if denominator else np.nan
        )
        records.append(record)

    output = pd.DataFrame(records).sort_values(keys).reset_index(drop=True)
    output = output.drop(columns=WEATHER_COLUMNS + ["weather_source"], errors="ignore")
    output = output.merge(
        weather_climatology,
        on=["district_key", "crop", "season"],
        how="left",
        validate="one_to_one",
    )
    if output[WEATHER_COLUMNS].isna().any().any():
        raise ValueError("Recommendation climatology merge produced missing weather")
    output.to_csv(PROCESSED_DIR / "recommendation_district_model.csv", index=False)
    return output


def build_yield_table(seasonal_weather):
    source = pd.read_csv(RAW_DIR / "yield_forecasting_model_ready.csv")
    source["crop"] = source["crop"].map(CROP_ALIASES)
    source = source[source["crop"].isin(CROPS)].copy()
    extracted_path = RAW_DIR / "bbs_extracted" / "bbs_district_crop_extracted.csv"
    if extracted_path.exists():
        extracted = pd.read_csv(extracted_path)
        extracted["season"] = extracted["crop"].map({
            "aman_rice": "Kharif 2", "boro_rice": "Rabi", "wheat": "Rabi",
            "maize": "Rabi + Kharif", "potato": "Rabi",
        })
        extracted["yield_t_ha"] = extracted["calculated_yield_t_ha"]
        extracted["agriculture_source"] = extracted["source_document"]
        extracted["source_spatial_level"] = "district"
        extracted["crop_variant"] = "total"
        extracted["weather_source"] = "not collected for this source row"
        for column in WEATHER_COLUMNS:
            extracted[column] = np.nan
        # Replace overlapping secondary-source rows with the directly extracted BBS tables.
        source = source[~source["harvest_year"].isin(extracted["harvest_year"].unique())].copy()
        for column in source.columns:
            if column not in extracted.columns:
                extracted[column] = np.nan
        source = pd.concat([source, extracted[source.columns.tolist() + [
            column for column in extracted.columns if column not in source.columns
        ]]], ignore_index=True, sort=False)
    # Direct BBS extraction carries the harmonized district key but not the
    # project display name, division, or centroid. Re-attach that canonical
    # geography explicitly; otherwise replacing all legacy years with BBS
    # rows would silently leave these predictors entirely missing.
    geography = pd.read_csv(RAW_DIR / "district_coordinates.csv")[[
        "district_key", "district", "division", "longitude", "latitude",
    ]]
    source = source.drop(
        columns=["district", "division", "longitude", "latitude"], errors="ignore"
    ).merge(geography, on="district_key", how="left", validate="many_to_one")
    if source[["district", "division", "longitude", "latitude"]].isna().any().any():
        raise ValueError("Canonical district geography merge produced missing values")
    soil = load_soil_features()
    source = source.drop(columns=[*SOIL_FEATURES, "soil_texture"], errors="ignore")
    source = source.merge(soil, on="district_key", how="left", validate="many_to_one")
    source = source.drop(
        columns=WEATHER_COLUMNS + [
            "weather_source", "weather_days_observed", "weather_window_start",
            "weather_window_end",
        ],
        errors="ignore",
    )
    source = source.merge(
        seasonal_weather,
        on=["district_key", "crop", "season", "harvest_year"],
        how="left",
        validate="one_to_one",
    )
    if source[WEATHER_COLUMNS].isna().any().any():
        missing = source.loc[
            source[WEATHER_COLUMNS].isna().any(axis=1),
            ["district_key", "crop", "season", "harvest_year"],
        ]
        raise ValueError(f"Yield weather merge produced {len(missing)} incomplete rows")
    source["reported_yield_t_ha"] = source["yield_t_ha"]
    valid_components = (
        source["area_ha"].gt(0)
        & source["production_tonnes"].ge(0)
        & source["area_ha"].notna()
        & source["production_tonnes"].notna()
    )
    source["canonical_yield_t_ha"] = np.where(
        valid_components,
        source["production_tonnes"] / source["area_ha"],
        np.nan,
    )
    source["yield_reconciliation_abs_t_ha"] = (
        source["reported_yield_t_ha"] - source["canonical_yield_t_ha"]
    ).abs()
    source["yield_reconciliation_status"] = np.select(
        [
            ~valid_components,
            source["reported_yield_t_ha"].isna(),
            source["yield_reconciliation_abs_t_ha"].le(0.05),
        ],
        ["invalid_components", "reported_missing", "within_rounding_tolerance"],
        default="material_difference",
    )
    source["record_usable_research_v2"] = (
        valid_components
        & source["canonical_yield_t_ha"].between(0.05, 60.0, inclusive="both")
    )
    source["yield_t_ha"] = source["canonical_yield_t_ha"]
    source = source.sort_values(["district_key", "crop", "harvest_year"]).reset_index(drop=True)
    source["previous_yield_t_ha"] = source.groupby(["district_key", "crop"])["yield_t_ha"].shift(1)
    source["previous_harvest_year"] = source.groupby(["district_key", "crop"])["harvest_year"].shift(1)
    source["previous_yield_gap_years"] = source["harvest_year"] - source["previous_harvest_year"]
    source["record_usable_for_yield_model"] = source["record_usable_research_v2"]
    source.to_csv(PROCESSED_DIR / "yield_canonical.csv", index=False)
    return source


def build_variable_dictionary():
    rows = [
        ("district", "Both", "District name", "text", "District", "BBS/BARC; harmonized", "Observed identifier", "Verified in prepared tables"),
        ("crop", "Both", "Crop identifier", "category", "Crop", "BBS/BARC", "Observed identifier", "Five proposal crops only"),
        ("period", "Yield", "Agricultural reporting period", "YYYY-YY", "District-year", "BBS/AgriClimateBD", "Observed", "Continuous 2014-15 through 2024-25 panel"),
        ("harvest_year", "Yield", "End year of reporting period", "year", "District-year", "Derived from period", "Derived", "Used for chronological splitting"),
        ("area_ha", "Yield", "Harvested/cultivated area", "hectare", "District-crop-year", "BBS yearbooks/AgriClimateBD", "Observed after season", "Excluded from yield model; scenario aggregation only"),
        ("production_tonnes", "Yield", "Total production", "metric tonne", "District-crop-year", "BBS yearbooks/AgriClimateBD", "Observed after season", "Never used as predictor"),
        ("yield_t_ha", "Yield", "Canonical yield target", "tonne/hectare", "District-crop-year", "Production divided by area", "Derived target", "Recomputed for all usable rows"),
        ("previous_yield_t_ha", "Yield", "Prior available yield", "tonne/hectare", "District-crop-year", "Derived from earlier target", "Known if prior harvest exists", "Gap recorded separately"),
        ("recommendation_label", "Recommendation", "Dominant BARC suitability class", "class 1-4", "District-crop-season", "BARC upazila zoning; area-weighted aggregation", "Static suitability target", "1 best, 4 least suitable"),
        ("soil_ph_h2o", "Both", "Depth-weighted Soil pH in water", "pH", "District centroid cell, 0-30 cm", "SoilGrids 2.0 WCS", "Static model estimate", "Mean converted from pH x10; Q05/Q50/Q95 retained in raw table"),
        ("soil_nitrogen_g_kg", "Both", "Depth-weighted total soil nitrogen", "g/kg", "District centroid cell, 0-30 cm", "SoilGrids 2.0 WCS", "Static model estimate", "Mean converted from cg/kg; 90% prediction interval retained"),
        ("soil_organic_carbon_g_kg", "Both", "Depth-weighted soil organic carbon", "g/kg", "District centroid cell, 0-30 cm", "SoilGrids 2.0 WCS", "Static model estimate", "Mean converted from dg/kg; 90% prediction interval retained"),
        ("sand_pct", "Both", "Depth-weighted sand fraction", "%", "District centroid cell, 0-30 cm", "SoilGrids 2.0 WCS", "Static model estimate", "Converted from g/kg; fractions sum near 100"),
        ("silt_pct", "Both", "Depth-weighted silt fraction", "%", "District centroid cell, 0-30 cm", "SoilGrids 2.0 WCS", "Static model estimate", "Converted from g/kg; fractions sum near 100"),
        ("clay_pct", "Both", "Depth-weighted clay fraction", "%", "District centroid cell, 0-30 cm", "SoilGrids 2.0 WCS", "Static model estimate", "Converted from g/kg; fractions sum near 100"),
        ("avg_temp_c", "Conditional", "Growing-window mean temperature", "degree C", "District-crop-season-year", "NASA POWER daily API; BARC/AFACI calendar", "Observed or scenario input", "Not known for a strict future forecast"),
        ("max_temp_c", "Conditional", "Growing-window maximum daily temperature", "degree C", "District-crop-season-year", "NASA POWER daily API; BARC/AFACI calendar", "Observed or scenario input", "Not known for a strict future forecast"),
        ("min_temp_c", "Conditional", "Growing-window minimum daily temperature", "degree C", "District-crop-season-year", "NASA POWER daily API; BARC/AFACI calendar", "Observed or scenario input", "Not known for a strict future forecast"),
        ("avg_humidity_pct", "Conditional", "Growing-window mean relative humidity", "%", "District-crop-season-year", "NASA POWER daily API; BARC/AFACI calendar", "Observed or scenario input", "Not known for a strict future forecast"),
        ("seasonal_rainfall_mm", "Conditional", "Growing-window precipitation total", "mm", "District-crop-season-year", "NASA POWER daily API; BARC/AFACI calendar", "Observed or scenario input", "Combined maize spans both supplied national windows"),
        ("solar_kwh_m2_day", "Conditional", "Growing-window mean surface solar radiation", "kWh/m2/day", "District-crop-season-year", "NASA POWER ALLSKY_SFC_SW_DWN", "Observed or scenario input", "Exact request retained in manifest"),
        ("wind_speed_m_s", "Conditional", "Growing-window mean 2 m wind speed", "m/s", "District-crop-season-year", "NASA POWER WS2M", "Observed or scenario input", "Exact request retained in manifest"),
        ("rain_free_days", "Conditional", "Days with precipitation below 1 mm", "days", "District-crop-season-year", "Derived from NASA POWER PRECTOTCORR", "Observed or scenario input", "Threshold declared in code"),
    ]
    frame = pd.DataFrame(rows, columns=[
        "variable", "module", "definition", "unit", "geographic_temporal_level",
        "claimed_source", "availability_at_prediction", "verification_note",
    ])
    frame.to_csv(PROCESSED_DIR / "variable_dictionary.csv", index=False)
    return frame


def build_manifest(rec, yld):
    raw_files = [
        "crop_recommendation_model_ready.csv",
        "yield_forecasting_model_ready.csv",
        "district_soilgrids_0_5cm.csv",
        "district_coordinates.csv",
        "bangladesh_crop_research_real_data.xlsx",
    ]
    bbs_dir = RAW_DIR / "bbs_extracted"
    if bbs_dir.exists():
        raw_files.extend([
            "bbs_extracted/bbs_district_crop_extracted.csv",
            "bbs_extracted/bbs_source_files.csv",
            "bbs_extracted/bbs_national_reconciliation.csv",
        ])
    nasa_dir = RAW_DIR / "nasa_power"
    if nasa_dir.exists():
        raw_files.extend([
            "nasa_power/bangladesh_64_districts_nasa_power_daily_2013_2025.csv",
            "nasa_power/nasa_power_request_manifest.csv",
            "nasa_power/nasa_power_validation.json",
        ])
    soilgrids_dir = RAW_DIR / "soilgrids_250m"
    if soilgrids_dir.exists():
        raw_files.extend([
            "soilgrids_250m/bangladesh_64_districts_soilgrids_long.csv",
            "soilgrids_250m/bangladesh_64_districts_soilgrids_0_30cm.csv",
            "soilgrids_250m/soilgrids_request_manifest.csv",
            "soilgrids_250m/soilgrids_validation.json",
        ])
    barc_dir = RAW_DIR / "barc"
    if barc_dir.exists():
        raw_files.extend([
            "barc/barc_source_manifest.csv",
            "barc/barc_validation.json",
        ])
    reconciliation_path = RAW_DIR / "bbs_extracted" / "bbs_national_reconciliation.csv"
    review_count = 0
    if reconciliation_path.exists():
        reconciliation = pd.read_csv(reconciliation_path)
        review_count = int(reconciliation["reconciliation_status"].ne("PASS").sum())
    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline": "research_v2",
        "raw_inputs": [
            {"file": name, "sha256": sha256(RAW_DIR / name), "bytes": (RAW_DIR / name).stat().st_size}
            for name in raw_files
        ],
        "outputs": {
            "recommendation_district_model.csv": {
                "rows": len(rec), "districts": int(rec["district_key"].nunique()),
                "crops": sorted(rec["crop"].unique().tolist()),
            },
            "yield_canonical.csv": {
                "rows": len(yld),
                "usable_rows": int(yld["record_usable_research_v2"].sum()),
                "years": sorted(yld["harvest_year"].unique().astype(int).tolist()),
            },
            "seasonal_weather_district_crop_year.csv": {
                "rows": 12 * len(CROP_CALENDAR_WINDOWS) * 64,
                "period": "2014-2025 harvest years",
            },
        },
        "unverified_provenance": [
            "The complete AgriClimateBD v2 source package and its data dictionary are not archived; it is therefore excluded from the canonical models.",
            f"{review_count} BBS crop-year tables remain outside the 0.5% national-control reconciliation tolerance and require independent transcription review.",
        ],
        "verified_provenance": [
            "Supplied BBS yearbook PDFs are registered by SHA-256 in bbs_source_files.csv.",
            "BBS district rows retain source document, table, PDF page, original unit, and extraction status.",
            "National-control reconciliation is recorded for every extracted crop-year table.",
            "NASA POWER daily responses for 64 district centroids are archived with seven parameters, request URLs, SHA-256 hashes and validation results for 2013-2025.",
            "Seasonal weather is deterministically aggregated with national windows digitized from the supplied BARC/AFACI crop calendars.",
            "SoilGrids 2.0 WCS GeoTIFF coverages, exact request URLs, hashes, native-unit conversions, three depths and Q05/Q50/mean/Q95 values are archived.",
            "BARC zoning spreadsheets, suitability maps and national crop calendars for the five crops are archived with SHA-256 hashes and validation results.",
        ],
    }
    (PROCESSED_DIR / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def run():
    ensure_project_dirs()
    seasonal_weather, weather_climatology = build_seasonal_weather()
    recommendation = build_recommendation_table(weather_climatology)
    yield_data = build_yield_table(seasonal_weather)
    dictionary = build_variable_dictionary()
    manifest = build_manifest(recommendation, yield_data)
    return {
        "recommendation_rows": len(recommendation),
        "yield_rows": len(yield_data),
        "yield_usable_rows": int(yield_data["record_usable_research_v2"].sum()),
        "dictionary_rows": len(dictionary),
        "manifest": manifest,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
