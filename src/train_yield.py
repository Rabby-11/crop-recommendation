import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .common import MODEL_DIR, RESULT_DIR, YIELD_FEATURES, ensure_dirs, load_yield, save_json


def make_pipeline(model, x):
    categorical = [c for c in YIELD_FEATURES if x[c].dtype == "object"]
    numeric = [c for c in YIELD_FEATURES if c not in categorical]
    prep = ColumnTransformer([
        ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                          ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), categorical),
        ("num", SimpleImputer(strategy="median"), numeric),
    ])
    return Pipeline([("preprocess", prep), ("model", model)])


def score(actual, predicted):
    return {"mae": mean_absolute_error(actual, predicted),
            "rmse": mean_squared_error(actual, predicted) ** 0.5,
            "r2": r2_score(actual, predicted)}


def train():
    ensure_dirs()
    df = load_yield().sort_values(["harvest_year", "crop", "district_key"])
    train_df = df[df["harvest_year"] <= 2019].copy()
    test_df = df[df["harvest_year"] == 2020].copy()
    external_df = df[df["harvest_year"] == 2022].copy()
    candidates = {
        "Mean baseline": DummyRegressor(strategy="mean"),
        "Random Forest": RandomForestRegressor(n_estimators=350, min_samples_leaf=2, max_features=0.8,
                                                 random_state=42, n_jobs=-1),
        "Extra Trees": ExtraTreesRegressor(n_estimators=350, min_samples_leaf=2, max_features=0.9,
                                             random_state=42, n_jobs=-1),
        "Histogram Gradient Boosting": HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05,
                                                                       l2_regularization=0.5, random_state=42),
    }
    results, fitted = {}, {}
    for name, estimator in candidates.items():
        pipe = make_pipeline(estimator, train_df[YIELD_FEATURES])
        pipe.fit(train_df[YIELD_FEATURES], train_df["yield_t_ha"])
        test_pred = np.maximum(0, pipe.predict(test_df[YIELD_FEATURES]))
        result = {"chronological_2019_20_test": score(test_df["yield_t_ha"], test_pred)}
        if len(external_df):
            external_pred = np.maximum(0, pipe.predict(external_df[YIELD_FEATURES]))
            result["external_2021_22_check"] = score(external_df["yield_t_ha"], external_pred)
        results[name] = result
        fitted[name] = pipe
    research_models = [name for name in results if "baseline" not in name.lower()]
    best_name = min(research_models, key=lambda n: results[n]["chronological_2019_20_test"]["rmse"])
    best = fitted[best_name]
    joblib.dump(best, MODEL_DIR / "yield_forecasting_model.joblib")
    for label, part in [("test", test_df), ("external", external_df)]:
        if len(part):
            pred = np.maximum(0, best.predict(part[YIELD_FEATURES]))
            pd.DataFrame({"district": part["district"], "crop": part["crop"], "period": part["period"],
                          "actual_yield_t_ha": part["yield_t_ha"], "predicted_yield_t_ha": pred,
                          "absolute_error": np.abs(part["yield_t_ha"].to_numpy() - pred)}).to_csv(
                              RESULT_DIR / f"yield_{label}_predictions.csv", index=False)
    test_pred = np.maximum(0, best.predict(test_df[YIELD_FEATURES]))
    plt.figure(figsize=(6, 5))
    plt.scatter(test_df["yield_t_ha"], test_pred, alpha=0.65, s=20)
    bound = max(float(test_df["yield_t_ha"].max()), float(test_pred.max()))
    plt.plot([0, bound], [0, bound], "--", color="black", linewidth=1)
    plt.xlabel("Actual yield (t/ha)"); plt.ylabel("Predicted yield (t/ha)")
    plt.title("2019–20 chronological yield test")
    plt.tight_layout(); plt.savefig(RESULT_DIR / "yield_actual_vs_predicted.png", dpi=180); plt.close()
    feature_names = best.named_steps["preprocess"].get_feature_names_out()
    importance = best.named_steps["model"].feature_importances_
    pd.DataFrame({"feature": feature_names, "importance": importance}).sort_values(
        "importance", ascending=False).head(30).to_csv(RESULT_DIR / "yield_feature_importance.csv", index=False)

    comparison_rows = []
    for name, metrics in results.items():
        for evaluation, values in metrics.items():
            comparison_rows.append({"model": name, "evaluation": evaluation, **values})
    pd.DataFrame(comparison_rows).to_csv(
        RESULT_DIR / "yield_model_comparison.csv", index=False)

    crop_rows = []
    for evaluation, part in [("chronological_2019_20_test", test_df),
                             ("external_2021_22_check", external_df)]:
        if not len(part):
            continue
        predictions = np.maximum(0, best.predict(part[YIELD_FEATURES]))
        evaluated = part[["crop", "yield_t_ha"]].copy()
        evaluated["prediction"] = predictions
        for crop, group in evaluated.groupby("crop"):
            crop_rows.append({"evaluation": evaluation, "crop": crop,
                              "rows": len(group), **score(group["yield_t_ha"], group["prediction"])})
    pd.DataFrame(crop_rows).to_csv(RESULT_DIR / "yield_metrics_by_crop.csv", index=False)
    save_json(RESULT_DIR / "yield_metrics.json", {
        "validation": "Train harvest years through 2019; test 2019-20; external check 2021-22",
        "train_rows": len(train_df), "test_rows": len(test_df), "external_rows": len(external_df),
        "best_model": best_name, "models": results,
    })
    return best_name, results[best_name]


if __name__ == "__main__":
    print(train())
