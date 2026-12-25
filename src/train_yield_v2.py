import json

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import (ExtraTreesRegressor, GradientBoostingRegressor,
                              HistGradientBoostingRegressor,
                              RandomForestRegressor)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor
from xgboost import XGBRegressor

from .evaluation import (conformal_quantile, grouped_bootstrap_regression,
                         interval_metrics, regression_metrics)
from .settings import (ARTIFACT_DIR, EXTERNAL_TEST_YEAR, FINAL_TEST_YEAR,
                       INTERVAL_ALPHA, PROCESSED_DIR, RANDOM_SEED, RESULT_DIR,
                       WEATHER_FEATURES, YIELD_CONDITIONAL_FEATURES,
                       YIELD_EX_ANTE_FEATURES, YIELD_WEATHER_ONLY_FEATURES,
                       ensure_project_dirs)


def make_pipeline(model, frame, features):
    categorical = [column for column in features if frame[column].dtype == "object"]
    numeric = [column for column in features if column not in categorical]
    preprocess = ColumnTransformer([
        ("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical),
        ("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ]), numeric),
    ])
    return Pipeline([("preprocess", preprocess), ("model", model)])


def candidate_models():
    return {
        "Linear regression": LinearRegression(),
        "Ridge": Ridge(alpha=10.0),
        "Decision tree": DecisionTreeRegressor(max_depth=8, min_samples_leaf=8, random_state=RANDOM_SEED),
        "Random forest": RandomForestRegressor(n_estimators=500, min_samples_leaf=3, max_features=0.8, random_state=RANDOM_SEED, n_jobs=-1),
        "Extra trees": ExtraTreesRegressor(n_estimators=500, min_samples_leaf=3, max_features=0.9, random_state=RANDOM_SEED, n_jobs=-1),
        "Gradient boosting": GradientBoostingRegressor(n_estimators=350, learning_rate=0.03, max_depth=2, min_samples_leaf=6, loss="huber", random_state=RANDOM_SEED),
        "Histogram gradient boosting": HistGradientBoostingRegressor(max_iter=350, learning_rate=0.04, max_leaf_nodes=15, l2_regularization=1.0, random_state=RANDOM_SEED),
        "XGBoost": XGBRegressor(n_estimators=500, learning_rate=0.025, max_depth=3, min_child_weight=5, subsample=0.85, colsample_bytree=0.85, reg_lambda=2.0, objective="reg:squarederror", random_state=RANDOM_SEED, n_jobs=-1),
    }


def baseline_prediction(train, validation, kind):
    global_mean = float(train["yield_t_ha"].mean())
    crop_mean = train.groupby("crop")["yield_t_ha"].mean()
    fallback = validation["crop"].map(crop_mean).fillna(global_mean).to_numpy()
    if kind == "Crop mean baseline":
        return fallback
    previous = validation["previous_yield_t_ha"].to_numpy(dtype=float)
    return np.where(np.isfinite(previous), previous, fallback)


class HistoricalBaseline(RegressorMixin, BaseEstimator):
    def __init__(self, kind):
        self.kind = kind

    def fit(self, frame, target):
        training = frame.copy()
        training["yield_t_ha"] = np.asarray(target, dtype=float)
        self.global_mean_ = float(training["yield_t_ha"].mean())
        self.crop_means_ = training.groupby("crop")["yield_t_ha"].mean().to_dict()
        return self

    def predict(self, frame):
        fallback = frame["crop"].map(self.crop_means_).fillna(self.global_mean_).to_numpy(dtype=float)
        if self.kind == "Crop mean baseline":
            return fallback
        previous = frame["previous_yield_t_ha"].to_numpy(dtype=float)
        return np.where(np.isfinite(previous), previous, fallback)


def rolling_years(frame):
    years = sorted(frame.loc[frame["harvest_year"] < FINAL_TEST_YEAR, "harvest_year"].unique())
    return [int(year) for year in years if (frame["harvest_year"] < year).sum() >= 500]


def rolling_model_selection(frame, features, mode):
    rows, prediction_rows = [], []
    models = candidate_models()
    validation_years = rolling_years(frame)
    for validation_year in validation_years:
        train = frame[frame["harvest_year"] < validation_year].copy()
        validation = frame[frame["harvest_year"] == validation_year].copy()
        for name in ("Crop mean baseline", "Previous-yield baseline"):
            prediction = baseline_prediction(train, validation, name)
            metrics = regression_metrics(validation["yield_t_ha"], prediction)
            rows.append({"feature_mode": mode, "model": name, "validation_year": validation_year,
                         "train_rows": len(train), "validation_rows": len(validation), **metrics})
            for index, actual, predicted in zip(validation.index, validation["yield_t_ha"], prediction):
                prediction_rows.append({"feature_mode": mode, "model": name,
                                        "validation_year": validation_year, "row_index": int(index),
                                        "actual": float(actual), "predicted": float(predicted),
                                        "absolute_error": float(abs(actual - predicted))})
        for name, estimator in models.items():
            pipeline = make_pipeline(estimator, train, features)
            pipeline.fit(train[features], train["yield_t_ha"])
            prediction = np.maximum(0, pipeline.predict(validation[features]))
            metrics = regression_metrics(validation["yield_t_ha"], prediction)
            rows.append({"feature_mode": mode, "model": name, "validation_year": validation_year,
                         "train_rows": len(train), "validation_rows": len(validation), **metrics})
            for index, actual, predicted in zip(validation.index, validation["yield_t_ha"], prediction):
                prediction_rows.append({"feature_mode": mode, "model": name,
                                        "validation_year": validation_year, "row_index": int(index),
                                        "actual": float(actual), "predicted": float(predicted),
                                        "absolute_error": float(abs(actual - predicted))})
    return pd.DataFrame(rows), pd.DataFrame(prediction_rows)


def evaluate_part(model, part, features, interval_half_width, label):
    prediction = np.maximum(0, model.predict(part[features]))
    output = part[["district", "district_key", "crop", "period", "harvest_year",
                   "area_ha", "production_tonnes", "yield_t_ha", "agriculture_source"]].copy()
    output["predicted_yield_t_ha"] = prediction
    output["lower_90_t_ha"] = np.maximum(0, prediction - interval_half_width)
    output["upper_90_t_ha"] = prediction + interval_half_width
    output["absolute_error_t_ha"] = np.abs(output["yield_t_ha"] - prediction)
    metrics = regression_metrics(output["yield_t_ha"], prediction)
    metrics["interval_90"] = interval_metrics(output["yield_t_ha"], output["lower_90_t_ha"], output["upper_90_t_ha"])
    metrics["bootstrap_95"] = grouped_bootstrap_regression(
        output, "district_key", "yield_t_ha", "predicted_yield_t_ha", iterations=1000, seed=RANDOM_SEED
    )
    output.to_csv(RESULT_DIR / f"yield_{label}_predictions.csv", index=False)
    return output, metrics


def crop_metrics(output, evaluation):
    rows = []
    for crop, part in output.groupby("crop"):
        rows.append({"evaluation": evaluation, "crop": crop, "rows": len(part),
                     **regression_metrics(part["yield_t_ha"], part["predicted_yield_t_ha"]),
                     **interval_metrics(part["yield_t_ha"], part["lower_90_t_ha"], part["upper_90_t_ha"])})
    return rows


def national_metrics(output, evaluation):
    rows = []
    for crop, part in output.groupby("crop"):
        actual_production = float(part["production_tonnes"].sum())
        predicted_production = float((part["predicted_yield_t_ha"] * part["area_ha"]).sum())
        total_area = float(part["area_ha"].sum())
        rows.append({
            "evaluation": evaluation, "crop": crop, "area_ha": total_area,
            "actual_production_t": actual_production,
            "predicted_production_t": predicted_production,
            "actual_weighted_yield_t_ha": actual_production / total_area,
            "predicted_weighted_yield_t_ha": predicted_production / total_area,
            "production_error_pct": 100 * (predicted_production - actual_production) / actual_production,
        })
    return rows


def weather_sensitivity(model, test, features):
    base = np.maximum(0, model.predict(test[features]))
    rows = []
    for feature in WEATHER_FEATURES:
        for direction, factor in (("lower", -1), ("higher", 1)):
            changed = test.copy()
            if "temp" in feature:
                changed[feature] = changed[feature] + factor * 1.0
                perturbation = "-1 degree C" if factor < 0 else "+1 degree C"
            else:
                changed[feature] = changed[feature] * (1 + factor * 0.10)
                perturbation = "-10%" if factor < 0 else "+10%"
            prediction = np.maximum(0, model.predict(changed[features]))
            rows.append({"feature": feature, "perturbation": perturbation,
                         "mean_prediction_change_t_ha": float(np.mean(prediction - base)),
                         "mean_absolute_change_t_ha": float(np.mean(np.abs(prediction - base)))})
    return pd.DataFrame(rows)


def run():
    ensure_project_dirs()
    frame = pd.read_csv(PROCESSED_DIR / "yield_canonical.csv")
    frame = frame[frame["record_usable_research_v2"]].copy().sort_values(["harvest_year", "district_key", "crop"])
    development = frame[frame["harvest_year"] < FINAL_TEST_YEAR].copy()
    locked_test = frame[frame["harvest_year"] == FINAL_TEST_YEAR].copy()
    external = frame[frame["harvest_year"] == EXTERNAL_TEST_YEAR].copy()

    modes = {
        "ex_ante": YIELD_EX_ANTE_FEATURES,
        "weather_only_hindcast": YIELD_WEATHER_ONLY_FEATURES,
        "combined_hindcast": YIELD_CONDITIONAL_FEATURES,
    }
    all_cv, all_oof = [], []
    for mode, features in modes.items():
        cv, oof = rolling_model_selection(development, features, mode)
        all_cv.append(cv); all_oof.append(oof)
    cv_results = pd.concat(all_cv, ignore_index=True)
    oof_predictions = pd.concat(all_oof, ignore_index=True)
    cv_results.to_csv(RESULT_DIR / "yield_rolling_cv_folds.csv", index=False)
    summary = cv_results.groupby(["feature_mode", "model"]).agg(
        rmse_mean=("rmse", "mean"), rmse_std=("rmse", "std"),
        mae_mean=("mae", "mean"), r2_mean=("r2", "mean"), mape_mean=("mape", "mean"),
    ).reset_index().sort_values(["feature_mode", "rmse_mean"])
    summary.to_csv(RESULT_DIR / "yield_model_selection.csv", index=False)

    metadata = {"task": "one_step_ahead_district_crop_yield_forecasting", "target": "canonical tonnes per hectare",
                "final_test_year": FINAL_TEST_YEAR, "external_test_year": EXTERNAL_TEST_YEAR,
                "feature_modes": {}, "locked_test_not_used_for_selection": True}
    crop_rows, national_rows = [], []
    fitted_models = {}
    for mode, features in modes.items():
        eligible = summary[summary["feature_mode"] == mode]
        best_name = eligible.iloc[0]["model"]
        if "baseline" in best_name.lower():
            model = HistoricalBaseline(best_name).fit(development[features], development["yield_t_ha"])
        else:
            estimator = candidate_models()[best_name]
            model = make_pipeline(estimator, development, features)
            model.fit(development[features], development["yield_t_ha"])
        selected_oof = oof_predictions[(oof_predictions["feature_mode"] == mode) & (oof_predictions["model"] == best_name)]
        interval_half_width = conformal_quantile(selected_oof["absolute_error"], INTERVAL_ALPHA)
        test_output, test_metrics = evaluate_part(model, locked_test, features, interval_half_width, f"{mode}_locked_test")
        external_output, external_metrics = evaluate_part(model, external, features, interval_half_width, f"{mode}_external")
        crop_rows.extend(crop_metrics(test_output, f"{mode}_locked_test")); crop_rows.extend(crop_metrics(external_output, f"{mode}_external"))
        national_rows.extend(national_metrics(test_output, f"{mode}_locked_test")); national_rows.extend(national_metrics(external_output, f"{mode}_external"))
        importance = permutation_importance(model, locked_test[features], locked_test["yield_t_ha"], scoring="neg_root_mean_squared_error", n_repeats=25, random_state=RANDOM_SEED, n_jobs=-1)
        pd.DataFrame({"feature": features, "importance_mean": importance.importances_mean,
                      "importance_std": importance.importances_std}).sort_values("importance_mean", ascending=False).to_csv(RESULT_DIR / f"yield_{mode}_permutation_importance.csv", index=False)
        joblib.dump(model, ARTIFACT_DIR / f"yield_{mode}_model.joblib")
        fitted_models[mode] = model
        metadata["feature_modes"][mode] = {
            "best_model": best_name, "features": features,
            "selection": "rolling-origin validation years; mean RMSE",
            "conformal_interval": {"nominal_coverage": 1 - INTERVAL_ALPHA, "half_width_t_ha": interval_half_width,
                                   "calibration_residuals": len(selected_oof)},
            "locked_test_metrics": test_metrics, "external_metrics": external_metrics,
        }

        # Deployment artifacts are fitted only after all locked evaluation is
        # complete. Their performance is represented by the unchanged locked
        # evaluation above, not by resubstitution metrics.
        if "baseline" in best_name.lower():
            deployment = HistoricalBaseline(best_name).fit(
                frame[features], frame["yield_t_ha"]
            )
        else:
            deployment = make_pipeline(candidate_models()[best_name], frame, features)
            deployment.fit(frame[features], frame["yield_t_ha"])
        deployment_name = f"yield_{mode}_deployment_model.joblib"
        joblib.dump(deployment, ARTIFACT_DIR / deployment_name)
        metadata["feature_modes"][mode]["deployment_artifact"] = deployment_name
        metadata["feature_modes"][mode]["deployment_training_years"] = [
            int(frame["harvest_year"].min()), int(frame["harvest_year"].max())
        ]

    pd.DataFrame(crop_rows).to_csv(RESULT_DIR / "yield_metrics_by_crop.csv", index=False)
    pd.DataFrame(national_rows).to_csv(RESULT_DIR / "yield_national_weighted_summary.csv", index=False)
    if "combined_hindcast" in fitted_models:
        sensitivity = weather_sensitivity(
            fitted_models["combined_hindcast"], locked_test,
            YIELD_CONDITIONAL_FEATURES,
        )
        sensitivity.insert(0, "status", "diagnostic_observed_weather_hindcast")
    else:  # pragma: no cover
        sensitivity = pd.DataFrame([{
            "status": "not_run", "reason": "Combined weather hindcast unavailable."
        }])
    sensitivity.to_csv(RESULT_DIR / "yield_weather_sensitivity.csv", index=False)

    ex_test = pd.read_csv(RESULT_DIR / "yield_ex_ante_locked_test_predictions.csv")
    plt.figure(figsize=(7, 5.5)); plt.scatter(ex_test["yield_t_ha"], ex_test["predicted_yield_t_ha"], alpha=.55, s=22)
    bound = max(ex_test["yield_t_ha"].max(), ex_test["predicted_yield_t_ha"].max())
    plt.plot([0, bound], [0, bound], "--", color="black", linewidth=1)
    plt.xlabel("Actual yield (t/ha)"); plt.ylabel("Predicted yield (t/ha)"); plt.title(f"Strict ex-ante model: locked {FINAL_TEST_YEAR} test")
    plt.tight_layout(); plt.savefig(RESULT_DIR / "yield_ex_ante_actual_vs_predicted.png", dpi=220); plt.close()

    metadata["limitations"] = [
        "NASA POWER daily weather is aggregated with national BARC/AFACI crop-calendar windows; these windows are not district-specific phenology.",
        "The strict ex-ante model excludes same-season weather because it is unknown at forecast issuance.",
        "Weather-only and combined observed-weather models are diagnostic hindcasts for RQ3, not operational pre-season forecasts.",
        "Conformal intervals rely on rolling-validation residual exchangeability, which may fail under source shift.",
        "The 2024-25 period is retained as a final temporal confirmation set and is not used for model selection.",
    ]
    (ARTIFACT_DIR / "yield_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
