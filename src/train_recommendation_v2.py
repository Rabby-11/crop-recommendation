import json

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (ExtraTreesClassifier, GradientBoostingClassifier,
                              RandomForestClassifier)
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.tree import DecisionTreeClassifier
from sklearn.svm import SVC

from .evaluation import classification_metrics
from .settings import (ARTIFACT_DIR, PROCESSED_DIR, RANDOM_SEED,
                       RECOMMENDATION_FEATURES, RESULT_DIR,
                       ensure_project_dirs)


def make_pipeline(model, frame):
    categorical = [column for column in RECOMMENDATION_FEATURES if frame[column].dtype == "object"]
    numeric = [column for column in RECOMMENDATION_FEATURES if column not in categorical]
    preprocess = ColumnTransformer([
        ("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical),
        ("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), numeric),
    ])
    return Pipeline([("preprocess", preprocess), ("model", model)])


def candidates():
    return {
        "Majority baseline": DummyClassifier(strategy="most_frequent"),
        "Logistic regression": LogisticRegression(max_iter=4000, class_weight="balanced", random_state=RANDOM_SEED),
        "Decision tree": DecisionTreeClassifier(max_depth=6, min_samples_leaf=8, class_weight="balanced", random_state=RANDOM_SEED),
        "Support vector machine": SVC(C=2.0, kernel="rbf", class_weight="balanced", probability=True, random_state=RANDOM_SEED),
        "Gradient boosting": GradientBoostingClassifier(n_estimators=250, learning_rate=0.04, max_depth=2, random_state=RANDOM_SEED),
        "Random forest": RandomForestClassifier(n_estimators=500, min_samples_leaf=3, class_weight="balanced", random_state=RANDOM_SEED, n_jobs=-1),
        "Extra trees": ExtraTreesClassifier(n_estimators=500, min_samples_leaf=3, class_weight="balanced", random_state=RANDOM_SEED, n_jobs=-1),
    }


def run():
    ensure_project_dirs()
    frame = pd.read_csv(PROCESSED_DIR / "recommendation_district_model.csv")
    x = frame[RECOMMENDATION_FEATURES]
    y = frame["recommendation_label"].astype(int)
    groups = frame["district_key"]

    outer = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_SEED)
    train_index, test_index = next(outer.split(x, y, groups=groups))
    train, test = frame.iloc[train_index].copy(), frame.iloc[test_index].copy()

    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED)
    rows = []
    model_specs = candidates()
    for model_name, estimator in model_specs.items():
        for fold, (fit_index, validation_index) in enumerate(
            cv.split(train[RECOMMENDATION_FEATURES], train["recommendation_label"], groups=train["district_key"]), start=1
        ):
            pipeline = make_pipeline(estimator, train)
            fit = train.iloc[fit_index]
            validation = train.iloc[validation_index]
            pipeline.fit(fit[RECOMMENDATION_FEATURES], fit["recommendation_label"])
            prediction = pipeline.predict(validation[RECOMMENDATION_FEATURES])
            probability = pipeline.predict_proba(validation[RECOMMENDATION_FEATURES])
            metrics = classification_metrics(validation["recommendation_label"], prediction, probability)
            rows.append({"model": model_name, "fold": fold,
                         "validation_districts": validation["district_key"].nunique(), **metrics})

    cv_results = pd.DataFrame(rows)
    cv_results.to_csv(RESULT_DIR / "recommendation_cv_folds.csv", index=False)
    summary = cv_results.groupby("model").agg(
        macro_f1_mean=("macro_f1", "mean"), macro_f1_std=("macro_f1", "std"),
        accuracy_mean=("accuracy", "mean"), balanced_accuracy_mean=("balanced_accuracy", "mean"),
        log_loss_mean=("log_loss", "mean"), calibration_error_mean=("expected_calibration_error_10bin", "mean"),
    ).reset_index().sort_values("macro_f1_mean", ascending=False)
    summary.to_csv(RESULT_DIR / "recommendation_model_selection.csv", index=False)
    eligible = summary[~summary["model"].str.contains("baseline", case=False)]
    best_name = eligible.iloc[0]["model"]
    best = make_pipeline(model_specs[best_name], train)
    best.fit(train[RECOMMENDATION_FEATURES], train["recommendation_label"])

    test_prediction = best.predict(test[RECOMMENDATION_FEATURES])
    test_probability = best.predict_proba(test[RECOMMENDATION_FEATURES])
    test_metrics = classification_metrics(test["recommendation_label"], test_prediction, test_probability)
    test_output = test[["district", "district_key", "crop", "season", "recommendation_label"]].copy()
    test_output["predicted_label"] = test_prediction
    test_output["predicted_probability"] = test_probability.max(axis=1)
    test_output.to_csv(RESULT_DIR / "recommendation_locked_test_predictions.csv", index=False)

    crop_rows = []
    for crop, part in test_output.groupby("crop"):
        crop_rows.append({"crop": crop, "rows": len(part), **classification_metrics(part["recommendation_label"], part["predicted_label"])})
    pd.DataFrame(crop_rows).to_csv(RESULT_DIR / "recommendation_metrics_by_crop.csv", index=False)

    matrix = confusion_matrix(test["recommendation_label"], test_prediction, labels=[1, 2, 3, 4])
    plt.figure(figsize=(6.6, 5.4))
    sns.heatmap(matrix, annot=True, fmt="d", cmap="Greens", xticklabels=[1, 2, 3, 4], yticklabels=[1, 2, 3, 4])
    plt.xlabel("Predicted suitability class"); plt.ylabel("BARC-derived class")
    plt.title("Locked unseen-district test")
    plt.tight_layout(); plt.savefig(RESULT_DIR / "recommendation_confusion_matrix.png", dpi=220); plt.close()

    importance = permutation_importance(
        best, test[RECOMMENDATION_FEATURES], test["recommendation_label"],
        scoring="f1_macro", n_repeats=30, random_state=RANDOM_SEED, n_jobs=-1,
    )
    pd.DataFrame({"feature": RECOMMENDATION_FEATURES,
                  "importance_mean": importance.importances_mean,
                  "importance_std": importance.importances_std}).sort_values(
        "importance_mean", ascending=False).to_csv(RESULT_DIR / "recommendation_permutation_importance.csv", index=False)

    metadata = {
        "task": "district_crop_suitability_classification",
        "target": "area-weighted dominant BARC class (1-4)",
        "best_model": best_name,
        "selection": "5-fold StratifiedGroupKFold on training districts; macro F1",
        "locked_test": "20% unseen districts selected once with GroupShuffleSplit(seed=42)",
        "train_rows": len(train), "test_rows": len(test),
        "train_districts": int(train["district_key"].nunique()),
        "test_districts": int(test["district_key"].nunique()),
        "features": RECOMMENDATION_FEATURES,
        "locked_test_metrics": test_metrics,
        "limitations": [
            "District-centroid predictors cannot represent within-district upazila variation.",
            "Predicted probabilities are not independently calibrated.",
            "The target is a district aggregation of BARC upazila zoning, not farm suitability.",
        ],
    }
    joblib.dump(best, ARTIFACT_DIR / "recommendation_model.joblib")
    deployment = make_pipeline(model_specs[best_name], frame)
    deployment.fit(frame[RECOMMENDATION_FEATURES], frame["recommendation_label"])
    joblib.dump(deployment, ARTIFACT_DIR / "recommendation_deployment_model.joblib")
    metadata["deployment_artifact"] = "recommendation_deployment_model.joblib"
    metadata["deployment_training_rows"] = len(frame)
    metadata["deployment_note"] = (
        "Refitted on all records only after locked-test evaluation; locked metrics belong to the evaluation artifact."
    )
    (ARTIFACT_DIR / "recommendation_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
