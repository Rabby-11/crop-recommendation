import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from .settings import RESULT_DIR, ensure_project_dirs


def run():
    ensure_project_dirs()
    sns.set_theme(style="whitegrid", context="notebook")

    recommendation = pd.read_csv(RESULT_DIR / "recommendation_model_selection.csv").sort_values("macro_f1_mean")
    plt.figure(figsize=(8, 4.8))
    plt.barh(recommendation["model"], recommendation["macro_f1_mean"], xerr=recommendation["macro_f1_std"], color="#26734f", alpha=.9)
    plt.xlabel("Mean grouped-CV macro F1"); plt.ylabel("")
    plt.title("Crop-suitability model selection")
    plt.tight_layout(); plt.savefig(RESULT_DIR / "recommendation_model_comparison.png", dpi=220); plt.close()

    yield_selection = pd.read_csv(RESULT_DIR / "yield_model_selection.csv")
    plt.figure(figsize=(10, 5.7))
    sns.barplot(data=yield_selection, x="rmse_mean", y="model", hue="feature_mode", palette=["#26734f", "#c08a21"])
    plt.xlabel("Mean rolling-origin RMSE (t/ha)"); plt.ylabel("")
    plt.title("Yield model selection by prediction-time feature availability")
    plt.legend(title="Feature mode")
    plt.tight_layout(); plt.savefig(RESULT_DIR / "yield_model_comparison.png", dpi=220); plt.close()

    predictions = pd.read_csv(RESULT_DIR / "yield_ex_ante_locked_test_predictions.csv").sort_values("predicted_yield_t_ha")
    display = predictions.reset_index(drop=True)
    plt.figure(figsize=(10, 5.4))
    x = range(len(display))
    plt.fill_between(x, display["lower_90_t_ha"], display["upper_90_t_ha"], color="#9bc5ad", alpha=.45, label="90% conformal interval")
    plt.scatter(x, display["yield_t_ha"], s=13, color="#a33b2b", alpha=.75, label="Actual")
    plt.plot(x, display["predicted_yield_t_ha"], color="#17583c", linewidth=1.2, label="Predicted")
    plt.xlabel("Locked-test observations ordered by prediction"); plt.ylabel("Yield (t/ha)")
    plt.title("Strict ex-ante yield predictions and uncertainty")
    plt.legend(); plt.tight_layout(); plt.savefig(RESULT_DIR / "yield_prediction_intervals.png", dpi=220); plt.close()


if __name__ == "__main__":
    run()
