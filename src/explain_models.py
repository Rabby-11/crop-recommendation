"""Generate reproducible global and local SHAP explanations for final models."""

from __future__ import annotations

import json

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.model_selection import GroupShuffleSplit

from .settings import (
    ARTIFACT_DIR,
    FINAL_TEST_YEAR,
    PROCESSED_DIR,
    RANDOM_SEED,
    RECOMMENDATION_FEATURES,
    RESULT_DIR,
    YIELD_EX_ANTE_FEATURES,
    ensure_project_dirs,
)


def original_feature_name(transformed_name: str, categorical: list[str]) -> str:
    name = transformed_name.split("__", 1)[-1]
    for feature in categorical:
        if name == feature or name.startswith(f"{feature}_"):
            return feature
    return name.replace("missingindicator_", "missing_")


def explain_pipeline(model, frame, features, identity_columns, output_prefix, task):
    preprocess = model.named_steps["preprocess"]
    estimator = model.named_steps["model"]
    x = frame[features]
    transformed = preprocess.transform(x)
    names = preprocess.get_feature_names_out().tolist()
    categorical = [column for column in features if frame[column].dtype == "object"]
    original = [original_feature_name(name, categorical) for name in names]

    explanation = shap.TreeExplainer(estimator)(transformed)
    values = np.asarray(explanation.values)
    if values.ndim == 3:
        global_values = np.abs(values).mean(axis=(0, 2))
    elif values.ndim == 2:
        global_values = np.abs(values).mean(axis=0)
    else:
        raise ValueError(f"Unexpected SHAP value shape for {task}: {values.shape}")

    transformed_global = pd.DataFrame({
        "transformed_feature": names,
        "original_feature": original,
        "mean_abs_shap": global_values,
    })
    global_frame = (
        transformed_global.groupby("original_feature", as_index=False)["mean_abs_shap"]
        .sum()
        .sort_values("mean_abs_shap", ascending=False)
    )
    global_frame.to_csv(RESULT_DIR / f"{output_prefix}_shap_global.csv", index=False)

    chart = global_frame.head(15).sort_values("mean_abs_shap")
    plt.figure(figsize=(8.2, 5.8))
    plt.barh(chart["original_feature"], chart["mean_abs_shap"], color="#26734d")
    plt.xlabel("Mean absolute SHAP value")
    plt.title(f"{task}: global SHAP importance")
    plt.tight_layout()
    plt.savefig(RESULT_DIR / f"{output_prefix}_shap_global.png", dpi=220)
    plt.close()

    predictions = model.predict(x)
    probability = model.predict_proba(x) if task == "Recommendation" else None
    local_rows = []
    for row_position, (_, record) in enumerate(frame.iterrows()):
        if values.ndim == 3:
            class_index = list(estimator.classes_).index(predictions[row_position])
            row_values = values[row_position, :, class_index]
            base_value = float(np.asarray(explanation.base_values)[row_position, class_index])
        else:
            row_values = values[row_position]
            base_raw = np.asarray(explanation.base_values)
            base_value = float(base_raw[row_position] if base_raw.ndim else base_raw)
        aggregated = {}
        for feature, value in zip(original, row_values):
            aggregated[feature] = aggregated.get(feature, 0.0) + float(value)
        for rank, (feature, value) in enumerate(
            sorted(aggregated.items(), key=lambda item: abs(item[1]), reverse=True)[:8],
            start=1,
        ):
            output = {column: record[column] for column in identity_columns}
            output.update({
                "prediction": float(predictions[row_position]),
                "predicted_probability": (
                    float(probability[row_position].max()) if probability is not None else np.nan
                ),
                "base_value": base_value,
                "rank": rank,
                "feature": feature,
                "shap_value": value,
                "direction": "increases prediction" if value > 0 else "decreases prediction",
            })
            local_rows.append(output)
    pd.DataFrame(local_rows).to_csv(
        RESULT_DIR / f"{output_prefix}_shap_local.csv", index=False
    )
    return {
        "status": "completed",
        "method": "SHAP TreeExplainer on final pipeline estimator",
        "explained_rows": len(frame),
        "global_features": len(global_frame),
        "local_top_features_per_row": 8,
    }


def run():
    ensure_project_dirs()
    rec = pd.read_csv(PROCESSED_DIR / "recommendation_district_model.csv")
    split = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_SEED)
    _, rec_test_index = next(
        split.split(rec, rec["recommendation_label"], groups=rec["district_key"])
    )
    rec_test = rec.iloc[rec_test_index].copy()
    rec_model = joblib.load(ARTIFACT_DIR / "recommendation_model.joblib")
    recommendation = explain_pipeline(
        rec_model,
        rec_test,
        RECOMMENDATION_FEATURES,
        ["district", "district_key", "crop", "season", "recommendation_label"],
        "recommendation",
        "Recommendation",
    )

    yld = pd.read_csv(PROCESSED_DIR / "yield_canonical.csv")
    yld_test = yld[
        yld["record_usable_research_v2"] & yld["harvest_year"].eq(FINAL_TEST_YEAR)
    ].copy()
    yield_model = joblib.load(ARTIFACT_DIR / "yield_ex_ante_model.joblib")
    yield_result = explain_pipeline(
        yield_model,
        yld_test,
        YIELD_EX_ANTE_FEATURES,
        ["district", "district_key", "crop", "period", "harvest_year", "yield_t_ha"],
        "yield_ex_ante",
        "Strict ex-ante yield",
    )

    result = {
        "shap_version": shap.__version__,
        "recommendation": recommendation,
        "yield_ex_ante": yield_result,
        "interpretation_warning": (
            "SHAP explains model behavior and associations; it does not establish causality."
        ),
    }
    (RESULT_DIR / "shap_explainability.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
