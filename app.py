"""Audited Streamlit dashboard. Primary yield estimates are strict ex-ante."""

import json

import joblib
import numpy as np
import pandas as pd
import streamlit as st

from src.settings import (ARTIFACT_DIR, CROPS, PROCESSED_DIR,
                          RECOMMENDATION_FEATURES, RESULT_DIR,
                          YIELD_CONDITIONAL_FEATURES, YIELD_EX_ANTE_FEATURES)

CROP_NAMES = {"aman_rice": "Aman rice", "boro_rice": "Boro rice", "wheat": "Wheat", "maize": "Maize", "potato": "Potato"}

st.set_page_config(page_title="Bangladesh Crop Research System", page_icon="🌾", layout="wide")
st.markdown("""
<style>
.stApp{background:#f5f7f6;color:#173228}.main .block-container{max-width:1380px;padding-top:1.4rem;padding-bottom:3rem}
#MainMenu,footer{visibility:hidden}header[data-testid="stHeader"]{background:transparent}
section[data-testid="stSidebar"]{background:#0d3426;border-right:1px solid #285141}section[data-testid="stSidebar"] *{color:#f8fbf9}
section[data-testid="stSidebar"] input,section[data-testid="stSidebar"] div[data-baseweb="select"]>div{background:#fff!important;color:#173228!important}
.hero{padding:34px 38px;border-radius:20px;background:linear-gradient(130deg,#0b3324,#1c6948);color:#fff;box-shadow:0 16px 38px rgba(15,58,40,.16);margin-bottom:20px}
.hero .tag{display:inline-block;padding:6px 11px;border:1px solid #ffffff40;border-radius:99px;background:#ffffff12;font-size:.72rem;font-weight:800;letter-spacing:.08em;text-transform:uppercase}
.hero h1{color:#fff;margin:13px 0 9px;font-size:clamp(1.9rem,3vw,3rem);line-height:1.1;letter-spacing:-.04em}.hero p{color:#dcebe3;max-width:850px;margin:0;line-height:1.65}
.status{display:flex;gap:9px;flex-wrap:wrap;margin-bottom:24px}.pill{background:#fff;border:1px solid #dce7e0;border-radius:99px;padding:8px 12px;font-size:.79rem;font-weight:650;color:#3f5c4e}.dot{display:inline-block;width:7px;height:7px;background:#2f9664;border-radius:50%;margin-right:6px}
.eyebrow{color:#2b7653;font-size:.72rem;font-weight:800;letter-spacing:.09em;text-transform:uppercase;margin-top:8px}.title{font-size:1.5rem;font-weight:780;margin:3px 0 12px;color:#173929}
.card{background:#fff;border:1px solid #dce7e0;border-radius:15px;padding:20px;min-height:126px}.card .k{color:#74847b;font-size:.72rem;font-weight:800;text-transform:uppercase}.card .v{color:#173b2a;font-size:1.4rem;font-weight:800;margin:8px 0}.card .n{color:#7d8b83;font-size:.78rem}
.note,.warning,.danger{border-radius:12px;padding:16px 18px;line-height:1.6;font-size:.86rem}.note{background:#fff;border:1px solid #dce7e0;color:#50655a}.warning{background:#fff9e9;border:1px solid #e8d9aa;color:#665722}.danger{background:#fff2f0;border:1px solid #e9c3bd;color:#762f28}
div.stButton>button{min-height:48px;border:0;border-radius:10px;background:linear-gradient(135deg,#1e6b49,#2e8b60);color:#fff;font-weight:800}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def load_models():
    return (
        joblib.load(ARTIFACT_DIR / "recommendation_deployment_model.joblib"),
        joblib.load(ARTIFACT_DIR / "yield_ex_ante_deployment_model.joblib"),
        joblib.load(ARTIFACT_DIR / "yield_combined_hindcast_deployment_model.joblib"),
    )


@st.cache_data
def load_data():
    rec = pd.read_csv(PROCESSED_DIR / "recommendation_district_model.csv")
    yld = pd.read_csv(PROCESSED_DIR / "yield_canonical.csv")
    rm = json.loads((ARTIFACT_DIR / "recommendation_metadata.json").read_text(encoding="utf-8"))
    ym = json.loads((ARTIFACT_DIR / "yield_metadata.json").read_text(encoding="utf-8"))
    rec_shap = pd.read_csv(RESULT_DIR / "recommendation_shap_global.csv")
    yield_shap = pd.read_csv(RESULT_DIR / "yield_ex_ante_shap_global.csv")
    national = pd.read_csv(RESULT_DIR / "national_2026_deployment_scenario.csv")
    return rec, yld, rm, ym, rec_shap, yield_shap, national


try:
    rec_model, yield_model, conditional_yield_model = load_models()
    rec_data, yield_data, rec_meta, yield_meta, rec_shap, yield_shap, national_outlook = load_data()
except Exception as error:
    st.error("The audited v2 datasets or artifacts could not be loaded.")
    st.code(str(error)); st.info("Run `python -m src.run_research`, then restart the app."); st.stop()

st.markdown("""<div class="hero"><span class="tag">Audited research decision support</span>
<h1>Bangladesh Crop Recommendation & Yield Forecasting</h1><p>District-level suitability classification and one-step-ahead yield estimation for Aman rice, Boro rice, wheat, maize and potato. Outputs are research estimates—not operational farm advice.</p></div>""", unsafe_allow_html=True)
st.markdown(f'<div class="status"><span class="pill"><i class="dot"></i>Audited v2 artifacts</span><span class="pill"><i class="dot"></i>{len(CROPS)} fixed crops</span><span class="pill"><i class="dot"></i>{rec_data["district"].nunique()} districts</span><span class="pill"><i class="dot"></i>Chronological validation</span></div>', unsafe_allow_html=True)

districts = sorted(rec_data["district"].dropna().unique())
with st.sidebar:
    st.markdown("## Analysis settings")
    district = st.selectbox("District", districts)
    district_rows = rec_data[rec_data["district"] == district]
    base = district_rows.iloc[0].copy()
    st.caption("Defaults are values in the audited district dataset.")
    st.markdown("---\n**Soil scenario**")
    ph = st.number_input("Soil pH", 3.0, 10.0, float(base.soil_ph_h2o), .1)
    nitrogen = st.number_input("Soil nitrogen (g/kg)", 0.0, 20.0, float(base.soil_nitrogen_g_kg), .05)
    carbon = st.number_input("Organic carbon (g/kg)", 0.0, 100.0, float(base.soil_organic_carbon_g_kg), .1)
    st.markdown("---\n**Suitability weather scenario**")
    rainfall = st.number_input("Seasonal rainfall (mm)", 0.0, 10000.0, float(base.seasonal_rainfall_mm), 10.0)
    mean_temp = st.number_input("Mean temperature (°C)", 5.0, 45.0, float(base.avg_temp_c), .1)
    max_temp = st.number_input("Maximum temperature (°C)", 5.0, 55.0, float(base.max_temp_c), .1)
    min_temp = st.number_input("Minimum temperature (°C)", -5.0, 40.0, float(base.min_temp_c), .1)
    humidity = st.number_input("Relative humidity (%)", 10.0, 100.0, float(base.avg_humidity_pct), .5)
    solar = st.number_input("Solar radiation (kWh/m²/day)", 0.0, 15.0, float(base.solar_kwh_m2_day), .1)
    wind = st.number_input("Wind speed at 2 m (m/s)", 0.0, 20.0, float(base.wind_speed_m_s), .1)
    rain_free = st.number_input("Rain-free days (<1 mm)", 0.0, 300.0, float(base.rain_free_days), 1.0)
    st.caption("Weather affects suitability and the explicitly labelled conditional scenario. It is excluded from the strict forecast.")
    st.markdown("---\n**Production scenario**")
    area = st.number_input("Planned harvested area (ha)", .1, 500000.0, 1000.0, 10.0)
    run = st.button("Run audited analysis", type="primary", use_container_width=True)

trusted = yield_data[yield_data.record_usable_research_v2].copy()
last_year = int(trusted.harvest_year.max()); forecast_year = last_year + 1
st.markdown('<div class="eyebrow">Scope</div><div class="title">Current research scenario</div>', unsafe_allow_html=True)
cards = [("District", district, "Prediction unit"), ("Forecast horizon", f"{last_year} → {forecast_year}", "One step ahead"), ("Suitability target", "BARC class 1–4", "District aggregation"), ("Area scenario", f"{area:,.1f} ha", "Not a yield predictor")]
for column, (key, value, note) in zip(st.columns(4), cards):
    with column: st.markdown(f'<div class="card"><div class="k">{key}</div><div class="v">{value}</div><div class="n">{note}</div></div>', unsafe_allow_html=True)


def suitability_for(crop):
    candidates = district_rows[district_rows.crop == crop]
    if candidates.empty: raise ValueError(f"Missing recommendation row: {district}, {crop}")
    outputs = []
    for _, row in candidates.iterrows():
        row = row.copy()
        row["soil_ph_h2o"], row["soil_nitrogen_g_kg"], row["soil_organic_carbon_g_kg"] = ph, nitrogen, carbon
        row["seasonal_rainfall_mm"], row["avg_temp_c"], row["avg_humidity_pct"] = rainfall, mean_temp, humidity
        row["max_temp_c"], row["min_temp_c"] = max_temp, min_temp
        row["solar_kwh_m2_day"], row["wind_speed_m_s"], row["rain_free_days"] = solar, wind, rain_free
        frame = pd.DataFrame([row[RECOMMENDATION_FEATURES]])
        label = int(rec_model.predict(frame)[0]); probs = rec_model.predict_proba(frame)[0]
        probability = float(probs[list(rec_model.classes_).index(label)])
        outputs.append((label, -probability, row.season, probability))
    return sorted(outputs)[0]


def yield_for(crop):
    all_history = yield_data[(yield_data.district == district) & (yield_data.crop == crop)].sort_values("harvest_year")
    history = trusted[(trusted.district == district) & (trusted.crop == crop)].sort_values("harvest_year")
    if all_history.empty: raise ValueError(f"Missing structural yield history: {district}, {crop}")
    # Some source panels legitimately contain only zero cultivated area for a
    # district/crop. Keep prior yield missing and let the fitted pipeline's
    # training-only imputer handle it; never invent an observed yield.
    row = all_history.iloc[-1].copy()
    if history.empty:
        previous_yield = np.nan
        previous_gap = np.nan
    else:
        previous = history.iloc[-1]
        previous_yield = float(previous.yield_t_ha)
        previous_gap = forecast_year - int(previous.harvest_year)
    row["harvest_year"] = forecast_year; row["previous_yield_t_ha"] = previous_yield
    row["previous_yield_gap_years"] = previous_gap
    prediction = max(0., float(yield_model.predict(pd.DataFrame([row[YIELD_EX_ANTE_FEATURES]]))[0]))
    half = float(yield_meta["feature_modes"]["ex_ante"]["conformal_interval"]["half_width_t_ha"])
    row["seasonal_rainfall_mm"], row["avg_temp_c"], row["avg_humidity_pct"] = rainfall, mean_temp, humidity
    row["max_temp_c"], row["min_temp_c"] = max_temp, min_temp
    row["solar_kwh_m2_day"], row["wind_speed_m_s"], row["rain_free_days"] = solar, wind, rain_free
    conditional = max(0., float(conditional_yield_model.predict(pd.DataFrame([row[YIELD_CONDITIONAL_FEATURES]]))[0]))
    conditional_half = float(yield_meta["feature_modes"]["combined_hindcast"]["conformal_interval"]["half_width_t_ha"])
    return (prediction, max(0., prediction-half), prediction+half,
            conditional, max(0., conditional-conditional_half), conditional+conditional_half,
            previous_yield)


if "audited_result" not in st.session_state: st.session_state.audited_result = None
if run:
    try:
        rows = []
        for crop in CROPS:
            label, _, season, probability = suitability_for(crop)
            forecast, lower, upper, conditional, conditional_lower, conditional_upper, previous = yield_for(crop)
            rows.append({"Crop": CROP_NAMES[crop], "Agricultural cropping season": season,
                         "Suitability class": label,
                         "Uncalibrated class probability": probability, "Previous yield (t/ha)": previous,
                         "Forecast yield (t/ha)": forecast, "Lower 90% (t/ha)": lower,
                         "Upper 90% (t/ha)": upper,
                         "Conditional weather scenario (t/ha)": conditional,
                         "Conditional lower 90% (t/ha)": conditional_lower,
                         "Conditional upper 90% (t/ha)": conditional_upper,
                         "Production scenario (t)": forecast*area})
        output = pd.DataFrame(rows).sort_values(["Suitability class", "Uncalibrated class probability"], ascending=[True, False]).reset_index(drop=True)
        output.insert(0, "Rank", np.arange(1, len(output)+1)); st.session_state.audited_result = output
    except Exception as error: st.error("Analysis failed."); st.code(str(error))

if st.session_state.audited_result is None:
    st.markdown('<div class="note" style="margin-top:22px"><b>No result generated.</b><br>Review the scenario and select Run audited analysis.</div>', unsafe_allow_html=True)
else:
    output = st.session_state.audited_result
    st.markdown('<br><div class="eyebrow">Model output</div><div class="title">Ranked research estimates</div>', unsafe_allow_html=True)
    st.dataframe(output, use_container_width=True, hide_index=True, column_config={
        "Uncalibrated class probability": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=1),
        "Previous yield (t/ha)": st.column_config.NumberColumn(format="%.2f"), "Forecast yield (t/ha)": st.column_config.NumberColumn(format="%.2f"),
        "Lower 90% (t/ha)": st.column_config.NumberColumn(format="%.2f"), "Upper 90% (t/ha)": st.column_config.NumberColumn(format="%.2f"),
        "Conditional weather scenario (t/ha)": st.column_config.NumberColumn(format="%.2f"),
        "Conditional lower 90% (t/ha)": st.column_config.NumberColumn(format="%.2f"),
        "Conditional upper 90% (t/ha)": st.column_config.NumberColumn(format="%.2f"),
        "Production scenario (t)": st.column_config.NumberColumn(format="%.0f")})
    st.download_button("Download scenario (CSV)", output.to_csv(index=False).encode(), f"{district}_scenario_{forecast_year}.csv", "text/csv")
    st.markdown('<div class="warning"><b>Interpretation:</b> class 1 is most suitable. The primary forecast is strict one-step-ahead and excludes unknown target-season weather. The conditional value is a user-defined weather scenario, not a weather forecast. Intervals are empirical and may fail under distribution shift. Production uses the strict forecast × entered area.</div>', unsafe_allow_html=True)

st.markdown('<br><div class="eyebrow">National scenario</div><div class="title">Five-crop 2026 outlook</div>', unsafe_allow_html=True)
national_display = national_outlook.copy()
national_display["crop"] = national_display["crop"].map(CROP_NAMES)
national_display = national_display.rename(columns={
    "crop": "Crop", "area_scenario_ha": "Latest-area scenario (ha)",
    "area_weighted_yield_scenario_t_ha": "Area-weighted yield scenario (t/ha)",
    "production_scenario_t": "Production scenario (t)",
    "lower_production_scenario_t": "Lower 90% production scenario (t)",
    "upper_production_scenario_t": "Upper 90% production scenario (t)",
})
st.dataframe(national_display[["Crop", "Latest-area scenario (ha)",
                              "Area-weighted yield scenario (t/ha)", "Production scenario (t)",
                              "Lower 90% production scenario (t)", "Upper 90% production scenario (t)"]],
             use_container_width=True, hide_index=True)
st.markdown('<div class="note"><b>National interpretation:</b> district yield predictions are aggregated using each crop’s latest observed district area. This is a reproducible research scenario, not an official area or production forecast.</div>', unsafe_allow_html=True)

st.markdown('<br><div class="eyebrow">Research evidence</div><div class="title">Validation and limitations</div>', unsafe_allow_html=True)
evaluation, explanation, method, provenance = st.tabs(["Evaluation", "Explainability", "Forecast definition", "Provenance"])
with evaluation:
    rm = rec_meta["locked_test_metrics"]; ym = yield_meta["feature_modes"]["ex_ante"]; locked = ym["locked_test_metrics"]; external = ym["external_metrics"]
    st.markdown(f"**Suitability — {rec_meta['best_model']}, 13 unseen districts**")
    a,b,c = st.columns(3); a.metric("Accuracy", f"{rm['accuracy']:.1%}"); b.metric("Balanced accuracy", f"{rm['balanced_accuracy']:.1%}"); c.metric("Macro F1", f"{rm['macro_f1']:.3f}")
    st.markdown(f"**Strict yield — {ym['best_model']}, locked {yield_meta['final_test_year']} test**")
    a,b,c,d = st.columns(4); a.metric("MAE", f"{locked['mae']:.3f} t/ha"); b.metric("RMSE", f"{locked['rmse']:.3f} t/ha"); c.metric("R²", f"{locked['r2']:.3f}"); d.metric("90% coverage", f"{locked['interval_90']['coverage']:.1%}")
    st.markdown(f'<div class="danger"><b>Temporal confirmation:</b> the later, untouched {yield_meta["external_test_year"]} BBS year produced R² {external["r2"]:.3f}, MAE {external["mae"]:.3f} t/ha and interval coverage {external["interval_90"]["coverage"]:.1%}. This is research validation, not authorization for operational decisions.</div>', unsafe_allow_html=True)
    weather_only = yield_meta["feature_modes"]["weather_only_hindcast"]["locked_test_metrics"]
    combined = yield_meta["feature_modes"]["combined_hindcast"]["locked_test_metrics"]
    st.markdown("**RQ3 diagnostic — observed target-season weather**")
    a,b,c = st.columns(3); a.metric("Weather-only RMSE", f"{weather_only['rmse']:.3f} t/ha"); b.metric("Combined RMSE", f"{combined['rmse']:.3f} t/ha"); c.metric("Strict ex-ante RMSE", f"{locked['rmse']:.3f} t/ha")
with explanation:
    st.markdown("**Global SHAP explanation on locked evaluation records**")
    left, right = st.columns(2)
    with left:
        st.caption("Suitability model")
        st.bar_chart(rec_shap.head(10).set_index("original_feature")["mean_abs_shap"])
    with right:
        st.caption("Strict yield model")
        st.bar_chart(yield_shap.head(10).set_index("original_feature")["mean_abs_shap"])
    st.caption("SHAP explains the trained models' associations; it does not prove that a variable causes the outcome. Row-level explanations are archived in results/research_v2.")
with method:
    st.markdown('<div class="note"><b>Recommendation</b> classifies a district–crop–season record into an aggregated BARC class; it does not estimate yield.<br><br><b>Strict yield forecasting</b> is one step ahead. Target-season production, area and weather are excluded. Prior yield is known at issuance. Area is applied only after prediction.<br><br><b>Conditional weather scenario</b> uses user-specified growing-season weather. It is supported by an observed-weather hindcast and must not be described as a pre-season forecast unless genuine forecast weather is supplied.</div>', unsafe_allow_html=True)
with provenance:
    st.markdown('<div class="note">BBS yearbooks are archived with checksums and reconciliation tables. NASA POWER contains seven daily variables for 64 district centroids from 2013–2025, including solar radiation and wind speed. Seasonal aggregation uses the supplied BARC/AFACI national crop calendars. SoilGrids retains original WCS request URLs, GeoTIFF hashes and uncertainty statistics. Five BBS national-control discrepancies remain explicitly flagged.</div>', unsafe_allow_html=True)

st.caption("Audited research build — not an operational advisory service")
