import json
import unittest

import joblib
import numpy as np
import pandas as pd

from src.settings import (ARTIFACT_DIR, CROPS, FINAL_TEST_YEAR, PROCESSED_DIR,
                          RECOMMENDATION_FEATURES, RESULT_DIR,
                          WEATHER_FEATURES, YIELD_EX_ANTE_FEATURES)
from src.settings import RAW_DIR


class ResearchV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = pd.read_csv(PROCESSED_DIR / "recommendation_district_model.csv")
        cls.yld = pd.read_csv(PROCESSED_DIR / "yield_canonical.csv")

    def test_five_proposal_crops_are_preserved(self):
        self.assertEqual(set(self.rec.crop.unique()), set(CROPS))
        self.assertEqual(set(self.yld.crop.unique()), set(CROPS))

    def test_recommendation_unit_is_unique(self):
        self.assertFalse(self.rec.duplicated(["district_key", "crop", "season"]).any())
        self.assertEqual(self.rec.district_key.nunique(), 64)

    def test_canonical_yield_is_production_divided_by_area(self):
        usable = self.yld[self.yld.record_usable_research_v2]
        np.testing.assert_allclose(usable.yield_t_ha, usable.production_tonnes / usable.area_ha, rtol=0, atol=1e-10)

    def test_ex_ante_features_exclude_leakage(self):
        forbidden = {"area_ha", "production_tonnes", "yield_t_ha", "canonical_yield_t_ha", "avg_temp_c", "seasonal_rainfall_mm"}
        self.assertTrue(forbidden.isdisjoint(YIELD_EX_ANTE_FEATURES))

    def test_saved_models_predict(self):
        rec_model = joblib.load(ARTIFACT_DIR / "recommendation_model.joblib")
        yld_model = joblib.load(ARTIFACT_DIR / "yield_ex_ante_model.joblib")
        self.assertIn(int(rec_model.predict(self.rec.iloc[[0]][RECOMMENDATION_FEATURES])[0]), {1, 2, 3, 4})
        row = self.yld[self.yld.record_usable_research_v2].iloc[[0]]
        self.assertTrue(np.isfinite(float(yld_model.predict(row[YIELD_EX_ANTE_FEATURES])[0])))

    def test_deployment_models_predict(self):
        rec_model = joblib.load(ARTIFACT_DIR / "recommendation_deployment_model.joblib")
        yld_model = joblib.load(ARTIFACT_DIR / "yield_ex_ante_deployment_model.joblib")
        self.assertIn(int(rec_model.predict(self.rec.iloc[[0]][RECOMMENDATION_FEATURES])[0]), {1, 2, 3, 4})
        row = self.yld[self.yld.record_usable_research_v2].iloc[[0]]
        self.assertTrue(np.isfinite(float(yld_model.predict(row[YIELD_EX_ANTE_FEATURES])[0])))

    def test_deployment_yield_covers_all_district_crop_scenarios(self):
        model = joblib.load(ARTIFACT_DIR / "yield_ex_ante_deployment_model.joblib")
        rows = []
        for (_, _), structural in self.yld.groupby(["district_key", "crop"]):
            row = structural.sort_values("harvest_year").iloc[-1].copy()
            usable = structural[structural.record_usable_research_v2].sort_values("harvest_year")
            if usable.empty:
                row["previous_yield_t_ha"] = np.nan
                row["previous_yield_gap_years"] = np.nan
            else:
                previous = usable.iloc[-1]
                row["previous_yield_t_ha"] = previous.yield_t_ha
                row["previous_yield_gap_years"] = 2026 - previous.harvest_year
            row["harvest_year"] = 2026
            rows.append(row)
        scenarios = pd.DataFrame(rows)
        predictions = model.predict(scenarios[YIELD_EX_ANTE_FEATURES])
        self.assertEqual(len(scenarios), 64 * 5)
        self.assertTrue(np.isfinite(predictions).all())

    def test_locked_year_not_used_for_model_selection(self):
        metadata = json.loads((ARTIFACT_DIR / "yield_metadata.json").read_text())
        self.assertTrue(metadata["locked_test_not_used_for_selection"])
        self.assertEqual(metadata["final_test_year"], FINAL_TEST_YEAR)

    def test_complete_structural_panel(self):
        counts = self.yld.groupby(["harvest_year", "crop"]).size()
        self.assertEqual(set(self.yld.harvest_year.unique()), set(range(2014, 2026)))
        self.assertTrue(counts.eq(64).all())
        self.assertEqual(len(self.yld), 12 * 5 * 64)

    def test_bbs_reconciliation_is_explicit(self):
        controls = pd.read_csv(RAW_DIR / "bbs_extracted" / "bbs_national_reconciliation.csv")
        self.assertEqual(len(controls), 60)
        self.assertEqual(set(controls.reconciliation_status), {"PASS", "REVIEW"})
        self.assertEqual(int((controls.reconciliation_status == "PASS").sum()), 55)

    def test_bbs_source_archive_has_all_registered_yearbooks(self):
        sources = pd.read_csv(RAW_DIR / "bbs_extracted" / "bbs_source_files.csv")
        self.assertEqual(len(sources), 9)
        self.assertEqual(set(sources.yearbook_edition), {2015, 2017, 2018, 2020, 2021, 2022, 2023, 2024, 2025})
        self.assertTrue(sources["sha256"].str.fullmatch(r"[0-9a-f]{64}").all())

    def test_nasa_power_archive_is_complete(self):
        weather_dir = RAW_DIR / "nasa_power"
        validation = json.loads((weather_dir / "nasa_power_validation.json").read_text())
        manifest = pd.read_csv(weather_dir / "nasa_power_request_manifest.csv")
        self.assertTrue(validation["complete"])
        self.assertEqual(validation["districts_observed"], 64)
        self.assertEqual(validation["rows_observed"], 303872)
        self.assertEqual(validation["duplicate_district_dates"], 0)
        self.assertEqual(validation["missing_null_values"], 0)
        self.assertEqual(len(manifest), 64)
        self.assertEqual(manifest["district_key"].nunique(), 64)
        self.assertTrue(manifest["response_sha256"].str.fullmatch(r"[0-9a-f]{64}").all())

    def test_seasonal_weather_is_complete(self):
        weather = pd.read_csv(PROCESSED_DIR / "seasonal_weather_district_crop_year.csv")
        self.assertEqual(len(weather), 12 * 8 * 64)
        self.assertEqual(weather["district_key"].nunique(), 64)
        self.assertFalse(weather[WEATHER_FEATURES].isna().any().any())
        merged = self.yld[WEATHER_FEATURES]
        self.assertFalse(merged.isna().any().any())

    def test_shap_outputs_exist_and_are_nonempty(self):
        for filename in ("recommendation_shap_global.csv", "recommendation_shap_local.csv",
                         "yield_ex_ante_shap_global.csv", "yield_ex_ante_shap_local.csv"):
            path = RESULT_DIR / filename
            self.assertTrue(path.exists(), filename)
            self.assertGreater(len(pd.read_csv(path)), 0, filename)

    def test_national_deployment_scenario_is_complete(self):
        district = pd.read_csv(RESULT_DIR / "district_2026_deployment_scenario.csv")
        national = pd.read_csv(RESULT_DIR / "national_2026_deployment_scenario.csv")
        self.assertEqual(len(district), 64 * 5)
        self.assertEqual(len(national), 5)
        self.assertTrue(district["forecast_yield_t_ha"].notna().all())
        self.assertTrue(national["area_weighted_yield_scenario_t_ha"].notna().all())
        self.assertTrue(national["districts"].eq(64).all())

    def test_soilgrids_archive_is_complete(self):
        soil_dir = RAW_DIR / "soilgrids_250m"
        validation = json.loads((soil_dir / "soilgrids_validation.json").read_text())
        manifest = pd.read_csv(soil_dir / "soilgrids_request_manifest.csv")
        long_data = pd.read_csv(soil_dir / "bangladesh_64_districts_soilgrids_long.csv")
        wide_data = pd.read_csv(soil_dir / "bangladesh_64_districts_soilgrids_0_30cm.csv")
        self.assertTrue(validation["complete"])
        self.assertEqual(validation["districts_observed"], 64)
        self.assertEqual(validation["coverages_observed"], 72)
        self.assertEqual(validation["long_rows_observed"], 1152)
        self.assertEqual(validation["missing_prediction_values"], 0)
        self.assertEqual(validation["invalid_interval_order"], 0)
        self.assertLessEqual(validation["maximum_sampling_distance_km"], 5.0)
        self.assertEqual(len(manifest), 72)
        self.assertTrue(manifest["response_sha256"].str.fullmatch(r"[0-9a-f]{64}").all())
        self.assertEqual(len(long_data), 1152)
        self.assertEqual(wide_data["district_key"].nunique(), 64)
        fractions = wide_data[["sand_pct", "silt_pct", "clay_pct"]].sum(axis=1)
        self.assertTrue(fractions.between(99.0, 101.0).all())

    def test_barc_source_archive_is_complete(self):
        barc_dir = RAW_DIR / "barc"
        validation = json.loads((barc_dir / "barc_validation.json").read_text())
        manifest = pd.read_csv(barc_dir / "barc_source_manifest.csv")
        self.assertTrue(validation["complete"])
        self.assertEqual(validation["files_observed"], 15)
        self.assertEqual(validation["common_district_upazila_keys"], 466)
        self.assertEqual(len(manifest), 15)
        self.assertTrue(manifest["sha256"].str.fullmatch(r"[0-9a-f]{64}").all())
        for check in validation["crop_checks"].values():
            self.assertEqual(check["rows"], 466)
            self.assertEqual(check["districts"], 64)
            self.assertEqual(check["missing_values"], 0)
            self.assertEqual(check["duplicate_district_upazila_keys"], 0)


if __name__ == "__main__":
    unittest.main()
