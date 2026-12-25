import json

import pandas as pd

from .settings import RESULT_DIR, ROOT


def markdown_table(frame):
    columns = list(frame.columns)
    rows = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for _, record in frame.iterrows():
        values = []
        for column in columns:
            value = record[column]
            values.append(f"{value:.3f}" if isinstance(value, float) else str(value))
        rows.append("| " + " | ".join(values) + " |")
    return "\n".join(rows)


def build():
    log = json.loads((RESULT_DIR / "experiment_log.json").read_text(encoding="utf-8"))
    recommendation = log["recommendation"]
    recommendation_metrics = recommendation["locked_test_metrics"]
    yield_mode = log["yield"]["feature_modes"]["ex_ante"]
    weather_mode = log["yield"]["feature_modes"]["weather_only_hindcast"]
    combined_mode = log["yield"]["feature_modes"]["combined_hindcast"]
    locked = yield_mode["locked_test_metrics"]
    external = yield_mode["external_metrics"]
    data = log["data"]
    crop_metrics = pd.read_csv(RESULT_DIR / "yield_metrics_by_crop.csv").copy()
    crop_metrics = crop_metrics[
        ["evaluation", "crop", "rows", "mae", "rmse", "r2", "mape", "bias", "coverage"]
    ]

    lines = [
        "# Reproducible Research Results",
        "",
        "This file is generated from `results/research_v2/experiment_log.json` and the saved crop-level evaluation output.",
        "",
        "## Dataset audit",
        "",
        f"- Recommendation rows: {data['recommendation_rows']}",
        f"- Usable yield rows: {data['yield_usable_rows']} of {data['yield_rows']}",
        "- Districts: 64",
        "- Crops: 5",
        "- Harvest years: 2014–2025",
        "",
        "## Crop recommendation",
        "",
        f"Best model: **{recommendation['best_model']}**",
        "",
        f"- Locked unseen-district accuracy: {recommendation_metrics['accuracy']:.3f}",
        f"- Balanced accuracy: {recommendation_metrics['balanced_accuracy']:.3f}",
        f"- Macro F1: {recommendation_metrics['macro_f1']:.3f}",
        "",
        "The holdout contains 13 districts excluded from model selection. The target is an area-weighted district aggregation of BARC upazila classes, not a farm-level recommendation.",
        "",
        "## Yield forecasting",
        "",
        f"Best strict ex-ante model: **{yield_mode['best_model']}**",
        "",
        "### Locked 2024 test",
        "",
        f"- MAE: {locked['mae']:.3f} t/ha",
        f"- RMSE: {locked['rmse']:.3f} t/ha",
        f"- R²: {locked['r2']:.3f}",
        f"- 90% interval coverage: {locked['interval_90']['coverage']:.1%}",
        "",
        "### Untouched 2025 temporal confirmation",
        "",
        f"- MAE: {external['mae']:.3f} t/ha",
        f"- RMSE: {external['rmse']:.3f} t/ha",
        f"- R²: {external['r2']:.3f}",
        f"- 90% interval coverage: {external['interval_90']['coverage']:.1%}",
        "",
        "The strict ex-ante model excludes current-season production, area, derived yield and observed target-season weather. Crop-level results must be reviewed because aggregate R² hides weaker performance for some crops.",
        "",
        "## RQ3: weather alone versus combined information",
        "",
        "These are retrospective hindcasts because they use observed target-season weather.",
        "",
        f"- Weather-only locked 2024 RMSE: {weather_mode['locked_test_metrics']['rmse']:.3f} t/ha",
        f"- Combined locked 2024 RMSE: {combined_mode['locked_test_metrics']['rmse']:.3f} t/ha",
        f"- Strict ex-ante locked 2024 RMSE: {locked['rmse']:.3f} t/ha",
        f"- Weather-only external 2025 RMSE: {weather_mode['external_metrics']['rmse']:.3f} t/ha",
        f"- Combined external 2025 RMSE: {combined_mode['external_metrics']['rmse']:.3f} t/ha",
        f"- Strict ex-ante external 2025 RMSE: {external['rmse']:.3f} t/ha",
        "",
        "Combined features substantially outperform weather alone, but adding observed weather only marginally improves the strict historical/soil model. This does not show that weather is unimportant; the 12-year sample, static soil support and national calendar windows limit attribution.",
        "",
        "## Explainability",
        "",
        "Global and row-level SHAP outputs are saved for the locked recommendation and strict yield test records. SHAP describes model associations, not causal effects.",
        "",
        "## Per-crop yield error",
        "",
        markdown_table(crop_metrics),
        "",
        "## Valid conclusion",
        "",
        "The system is a reproducible academic decision-support prototype. It is not approved for government or farm operational decisions without field validation, governance, forecast-weather integration and resolution of the documented source discrepancies.",
    ]
    output = ROOT / "RESEARCH_RESULTS.md"
    output.write_text("\n".join(lines), encoding="utf-8")
    return output


if __name__ == "__main__":
    print(build())
