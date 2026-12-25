from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
ARTIFACT_DIR = ROOT / "artifacts"
RESULT_DIR = ROOT / "results" / "research_v2"
DOCS_DIR = ROOT / "docs"

RANDOM_SEED = 42
FINAL_TEST_YEAR = 2024
EXTERNAL_TEST_YEAR = 2025
INTERVAL_ALPHA = 0.10

CROPS = ["aman_rice", "boro_rice", "wheat", "maize", "potato"]
CROP_ALIASES = {
    "aman": "aman_rice",
    "aman_rice": "aman_rice",
    "boro": "boro_rice",
    "boro_rice": "boro_rice",
    "wheat": "wheat",
    "maize": "maize",
    "potato": "potato",
}

STATIC_FEATURES = [
    "crop", "division", "season", "soil_texture", "longitude", "latitude",
    "soil_ph_h2o", "soil_nitrogen_g_kg", "soil_organic_carbon_g_kg",
    "sand_pct", "silt_pct", "clay_pct",
]

WEATHER_FEATURES = [
    "avg_temp_c", "max_temp_c", "min_temp_c", "avg_humidity_pct",
    "seasonal_rainfall_mm", "solar_kwh_m2_day", "wind_speed_m_s",
    "rain_free_days",
]

RECOMMENDATION_FEATURES = STATIC_FEATURES + WEATHER_FEATURES

# Strict one-step-ahead features: all values can be available before the target harvest.
YIELD_EX_ANTE_FEATURES = STATIC_FEATURES + [
    "harvest_year", "previous_yield_t_ha", "previous_yield_gap_years",
]

# Conditional hindcast/scenario features: requires expected or observed seasonal weather.
YIELD_CONDITIONAL_FEATURES = YIELD_EX_ANTE_FEATURES + WEATHER_FEATURES

# Diagnostic hindcast used only to answer proposal RQ3. These variables are
# observed over the target growing season, so this feature set is not presented
# as an operational pre-season forecast.
YIELD_WEATHER_ONLY_FEATURES = [
    "crop", "season", "harvest_year", *WEATHER_FEATURES,
]


def ensure_project_dirs():
    for path in (PROCESSED_DIR, ARTIFACT_DIR, RESULT_DIR, DOCS_DIR):
        path.mkdir(parents=True, exist_ok=True)
