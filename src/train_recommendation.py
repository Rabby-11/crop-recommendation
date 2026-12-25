import joblib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             classification_report, confusion_matrix, f1_score)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .common import MODEL_DIR, REC_FEATURES, RESULT_DIR, ensure_dirs, load_recommendation, save_json


def make_pipeline(model, x):
    categorical = [c for c in REC_FEATURES if x[c].dtype == "object"]
    numeric = [c for c in REC_FEATURES if c not in categorical]
    prep = ColumnTransformer([
        ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                          ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical),
        ("num", Pipeline([("imputer", SimpleImputer(strategy="median")),
                          ("scale", StandardScaler())]), numeric),
    ])
    return Pipeline([("preprocess", prep), ("model", model)])


def train():
    ensure_dirs()
    df = load_recommendation()
    x, y = df[REC_FEATURES], df["recommendation_label"].astype(int)
    split = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
    train_idx, test_idx = next(split.split(x, y, groups=df["district_key"]))
    candidates = {
        "Majority-class baseline": DummyClassifier(strategy="most_frequent"),
        "Random Forest": RandomForestClassifier(n_estimators=350, class_weight="balanced", min_samples_leaf=2,
                                                  random_state=42, n_jobs=-1),
        "Extra Trees": ExtraTreesClassifier(n_estimators=350, class_weight="balanced", min_samples_leaf=2,
                                              random_state=42, n_jobs=-1),
    }
    results, fitted = {}, {}
    for name, estimator in candidates.items():
        pipe = make_pipeline(estimator, x)
        pipe.fit(x.iloc[train_idx], y.iloc[train_idx])
        pred = pipe.predict(x.iloc[test_idx])
        results[name] = {
            "accuracy": accuracy_score(y.iloc[test_idx], pred),
            "balanced_accuracy": balanced_accuracy_score(y.iloc[test_idx], pred),
            "macro_f1": f1_score(y.iloc[test_idx], pred, average="macro"),
            "confusion_matrix": confusion_matrix(y.iloc[test_idx], pred, labels=[1, 2, 3, 4]).tolist(),
            "classification_report": classification_report(y.iloc[test_idx], pred, output_dict=True, zero_division=0),
        }
        fitted[name] = pipe
    research_models = [name for name in results if "baseline" not in name.lower()]
    best_name = max(research_models, key=lambda n: results[n]["macro_f1"])
    best = fitted[best_name]
    joblib.dump(best, MODEL_DIR / "crop_recommendation_model.joblib")
    best_pred = best.predict(x.iloc[test_idx])
    pd.DataFrame({"actual": y.iloc[test_idx].to_numpy(), "predicted": best.predict(x.iloc[test_idx]),
                  "district": df.iloc[test_idx]["district"].to_numpy(),
                  "crop": df.iloc[test_idx]["crop"].to_numpy()}).to_csv(
                      RESULT_DIR / "recommendation_test_predictions.csv", index=False)
    matrix = confusion_matrix(y.iloc[test_idx], best_pred, labels=[1, 2, 3, 4])
    plt.figure(figsize=(6, 5))
    sns.heatmap(matrix, annot=True, fmt="d", cmap="Blues", xticklabels=[1, 2, 3, 4], yticklabels=[1, 2, 3, 4])
    plt.xlabel("Predicted class"); plt.ylabel("Actual class"); plt.title("Crop suitability confusion matrix")
    plt.tight_layout(); plt.savefig(RESULT_DIR / "recommendation_confusion_matrix.png", dpi=180); plt.close()
    feature_names = best.named_steps["preprocess"].get_feature_names_out()
    importance = best.named_steps["model"].feature_importances_
    pd.DataFrame({"feature": feature_names, "importance": importance}).sort_values(
        "importance", ascending=False).head(30).to_csv(RESULT_DIR / "recommendation_feature_importance.csv", index=False)
    save_json(RESULT_DIR / "recommendation_metrics.json", {
        "validation": "20% completely unseen districts using GroupShuffleSplit, random_state=42",
        "train_rows": len(train_idx), "test_rows": len(test_idx), "best_model": best_name,
        "models": results,
    })
    pd.DataFrame([
        {"model": name,
         "accuracy": metrics["accuracy"],
         "balanced_accuracy": metrics["balanced_accuracy"],
         "macro_f1": metrics["macro_f1"]}
        for name, metrics in results.items()
    ]).sort_values("macro_f1", ascending=False).to_csv(
        RESULT_DIR / "recommendation_model_comparison.csv", index=False)
    return best_name, results[best_name]


if __name__ == "__main__":
    print(train())
