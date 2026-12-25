from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"
MODEL_DIR = ROOT / "models"
RESULT_DIR = ROOT / "results"

REC_FEATURES = [
    "crop", "division", "season", "soil_texture", "longitude", "latitude",
    "soil_ph_h2o", "soil_nitrogen_g_kg", "soil_organic_carbon_g_kg",
    "sand_pct", "silt_pct", "clay_pct", "avg_temp_c", "max_temp_c",
    "min_temp_c", "avg_humidity_pct", "seasonal_rainfall_mm",
    "solar_kwh_m2_day", "wind_speed_m_s", "evapotranspiration_mm_day",
]

YIELD_FEATURES = [
    "crop", "division", "season", "soil_texture",
    "harvest_year", "area_ha", "longitude", "latitude", "avg_temp_c",
    "max_temp_c", "min_temp_c", "avg_humidity_pct", "seasonal_rainfall_mm",
    "solar_kwh_m2_day", "wind_speed_m_s", "evapotranspiration_mm_day",
    "soil_ph_h2o", "soil_nitrogen_g_kg", "soil_organic_carbon_g_kg",
    "sand_pct", "silt_pct", "clay_pct", "previous_yield_t_ha",
    "previous_yield_gap_years",
]

CROPS = ["aman_rice", "boro_rice", "wheat", "maize", "potato"]


def ensure_dirs():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)


def load_recommendation():
    return pd.read_csv(DATA_DIR / "crop_recommendation_model_ready.csv")


def load_yield():
    df = pd.read_csv(DATA_DIR / "yield_forecasting_model_ready.csv")
    return df[df["record_usable_for_yield_model"] == True].copy()  # noqa: E712


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value


def save_json(path, payload):
    path.write_text(json.dumps(json_safe(payload), indent=2), encoding="utf-8")
