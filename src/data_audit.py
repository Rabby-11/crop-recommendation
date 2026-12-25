import pandas as pd
from .common import DATA_DIR, RESULT_DIR, ensure_dirs, load_recommendation, load_yield, save_json


def run():
    ensure_dirs()
    rec = load_recommendation()
    raw_yield = pd.read_csv(DATA_DIR / "yield_forecasting_model_ready.csv")
    usable = load_yield()
    audit = {
        "recommendation_rows": len(rec),
        "yield_rows_total": len(raw_yield),
        "yield_rows_usable": len(usable),
        "districts": int(raw_yield["district_key"].nunique()),
        "crops": sorted(raw_yield["crop"].dropna().unique()),
        "periods": sorted(raw_yield["period"].dropna().unique()),
        "duplicate_yield_keys": int(raw_yield.duplicated(["district_key", "crop", "period", "season"]).sum()),
        "missing_recommendation_targets": int(rec["recommendation_label"].isna().sum()),
        "missing_usable_yield_targets": int(usable["yield_t_ha"].isna().sum()),
        "excluded_zero_area_rows": int((~raw_yield["record_usable_for_yield_model"]).sum()),
    }
    save_json(RESULT_DIR / "data_audit.json", audit)
    return audit


if __name__ == "__main__":
    print(run())
