"""Validate and register supplied official BARC zoning data, maps and calendars."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BARC_DIR = PROJECT_ROOT / "data" / "raw" / "barc"
ZONING_DIR = BARC_DIR / "crop_zoning"
CALENDAR_DIR = BARC_DIR / "crop_calendars"
MANIFEST_FILE = BARC_DIR / "barc_source_manifest.csv"
VALIDATION_FILE = BARC_DIR / "barc_validation.json"
CROPS = ("Aman", "Boro", "Wheat", "Maize", "Potato")
AREA_COLUMNS = (
    "Very Suitable", "Suitable", "Moderately Suitable",
    "Marginally Suitable", "Not Suitable",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate() -> dict:
    records = []
    crop_keys = {}
    crop_checks = {}
    for crop in CROPS:
        table_path = ZONING_DIR / f"{crop}-zone.xls"
        map_path = ZONING_DIR / f"{crop.lower()}-fin.jpg"
        calendar_path = CALENDAR_DIR / f"images_crop_calender_{crop}1.jpg"
        for path, file_role in (
            (table_path, "crop_zoning_data"),
            (map_path, "crop_suitability_map"),
            (calendar_path, "national_crop_calendar"),
        ):
            if not path.exists():
                raise FileNotFoundError(path)
            record = {
                "crop": crop,
                "file_role": file_role,
                "file": path.relative_to(PROJECT_ROOT).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            if path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                with Image.open(path) as image:
                    record["image_width_px"] = image.width
                    record["image_height_px"] = image.height
            records.append(record)

        data = pd.read_excel(table_path, sheet_name="Zone-En")
        zone_column = f"{crop} Zone"
        required = {"District Name", "Upazila Name", *AREA_COLUMNS, "Total Area", zone_column}
        if missing := required.difference(data.columns):
            raise ValueError(f"{table_path.name} lacks columns {sorted(missing)}")
        key = data["District Name"].astype(str).str.strip() + "|" + data["Upazila Name"].astype(str).str.strip()
        crop_keys[crop] = set(key)
        classified_area = data[list(AREA_COLUMNS)].sum(axis=1)
        difference = (classified_area - data["Total Area"]).abs()
        crop_checks[crop] = {
            "rows": int(len(data)),
            "districts": int(data["District Name"].nunique()),
            "duplicate_district_upazila_keys": int(key.duplicated().sum()),
            "missing_values": int(data[list(required)].isna().sum().sum()),
            "negative_area_values": int((data[[*AREA_COLUMNS, "Total Area"]] < 0).sum().sum()),
            "area_reconciliation_max_abs_ha": float(difference.max()),
            "area_reconciliation_rows_over_0_01_ha": int((difference > 0.01).sum()),
            "total_area_ha": float(data["Total Area"].sum()),
            "zone_classes": sorted(data[zone_column].astype(int).unique().tolist()),
        }

    common_keys = set.intersection(*crop_keys.values())
    manifest = pd.DataFrame(records).sort_values(["crop", "file_role"])
    manifest.to_csv(MANIFEST_FILE, index=False)
    validation = {
        "generated_utc": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "source": "Bangladesh Agricultural Research Council crop zoning and crop calendar downloads",
        "official_download_page": "https://apps.barc.gov.bd/cropzoning/homes/downloads/1",
        "crop_calendar_page": "https://apps.barc.gov.bd/cropcalendar/",
        "crops": list(CROPS),
        "files_observed": len(records),
        "common_district_upazila_keys": len(common_keys),
        "crop_checks": crop_checks,
    }
    validation["complete"] = all(
        check["rows"] == 466
        and check["districts"] == 64
        and check["duplicate_district_upazila_keys"] == 0
        and check["missing_values"] == 0
        and check["negative_area_values"] == 0
        and check["area_reconciliation_rows_over_0_01_ha"] == 0
        and check["zone_classes"] == [1, 2, 3, 4]
        for check in crop_checks.values()
    ) and len(common_keys) == 466 and len(records) == 15
    VALIDATION_FILE.write_text(json.dumps(validation, indent=2), encoding="utf-8")
    return validation


if __name__ == "__main__":
    result = validate()
    print(json.dumps(result, indent=2))
    if not result["complete"]:
        raise SystemExit("BARC validation failed")
