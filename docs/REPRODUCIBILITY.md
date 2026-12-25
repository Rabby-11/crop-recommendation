# Reproducibility

## Environment setup (Windows PowerShell)

Run from the directory containing `app.py`:

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Verify the included build

```powershell
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

Expected test result: 17 tests, `OK`. The app uses all-data deployment artifacts;
reported metrics belong to the separate evaluation artifacts.

## Reproduce the full experiment

```powershell
python -m src.run_research
python -m src.build_research_summary
python -m unittest discover -s tests -v
```

The reference run took 537.85 seconds. Re-running overwrites generated results and
artifacts but not the official raw source files. The experiment log records package
versions, seed, timestamps and input hashes.

## Optional source refresh

```powershell
python -m src.download_nasa_power
python -m src.download_soilgrids
python -m src.validate_barc_sources
python -m src.extract_bbs_yearbooks --force
```

A refresh may change results if an upstream service changes. Keep the archived
source package when reproducing the submitted numbers.

## Primary result files

- `recommendation_model_selection.csv` and grouped fold file
- `yield_model_selection.csv` and rolling-origin fold file
- locked/external predictions for all three feature modes
- crop-level and national weighted summaries
- conformal interval and actual-vs-predicted figures
- permutation importance, SHAP global/local outputs and sensitivity table
- model metadata JSON and experiment log JSON
- district and national 2026 deployment-scenario CSV files
