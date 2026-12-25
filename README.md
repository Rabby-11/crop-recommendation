# Bangladesh Crop Recommendation and National Yield Forecasting

Professional, reproducible undergraduate research implementation for Aman rice,
Boro rice, wheat, maize and potato. The project has two separate linked tasks:

1. district–crop–season suitability classification (aggregated BARC class 1–4);
2. one-step-ahead district–crop yield forecasting (tonnes/hectare), with
   retrospective national aggregation for evaluation.

The primary yield forecast is leakage-controlled: target-year area, production,
derived yield and observed target-season weather are excluded. The dashboard also
shows a separately labelled conditional weather scenario; it is not presented as a
weather forecast.

## Quick start in VS Code (Windows PowerShell)

Easiest option: double-click `RUN_APP.bat`. It creates `.venv`, installs the pinned
packages and starts Streamlit without requiring PowerShell activation.

Open the folder containing `app.py`, then run:

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

Open `http://localhost:8501` if the browser does not open automatically. The trained
deployment artifacts are included, so retraining is not required merely to run the
app. Use scikit-learn 1.8.0 as pinned in `requirements.txt`.

## Rebuild every research result

```powershell
python -m src.run_research
python -m src.build_research_summary
python -m unittest discover -s tests -v
```

The full experiment takes about 9 minutes on the reference machine. Source-download
scripts are optional and should be used only when intentionally refreshing NASA
POWER or SoilGrids data.

## Verified data scope

- BBS: 3,840 district–crop–year rows, 2014–2025, 64 districts, five crops
- Usable yield records: 3,718; 122 structural zero/invalid-area records retained and flagged
- NASA POWER: 303,872 district-days, 2013–2025, seven variables, no missing values
- Seasonal weather: 6,144 district–crop-window–year rows, complete
- SoilGrids: six properties, three depths, mean/Q05/Q50/Q95, 64 district centroids
- BARC: five zoning spreadsheets, five suitability maps and five crop calendars
- BBS controls: 55 of 60 crop-year tables reconcile within 0.5%; five are flagged

## Main outputs

- `data/processed/`: canonical datasets, variable dictionary and manifest
- `artifacts/`: locked-evaluation and all-data deployment pipelines
- `results/research_v2/`: fold scores, predictions, metrics, intervals, SHAP and figures
- `docs/`: audit, methods, provenance, proposal compliance and limitations
- `app.py`: professional Streamlit research dashboard
- `tests/test_research_v2.py`: 17 automated integrity tests

## Scientific status

This is submission-ready as a transparent academic research prototype. It is not
approved for government or farm operational decisions. Remaining requirements
include independent review of five BBS inconsistencies, district-specific crop
calendars, genuine forecast-weather inputs, prospective field validation,
probability calibration, monitoring, security and governance approval.

The included 2026 national outlook aggregates all 64 district predictions using
latest observed area as an explicit scenario; it is not an official production forecast.
