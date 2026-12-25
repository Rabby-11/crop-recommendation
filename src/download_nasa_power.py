"""Download reproducible NASA POWER daily weather for all 64 Bangladesh districts.

The script uses the project's existing GADM-derived district centroids, archives
each unmodified NASA JSON response, and writes a combined analysis-ready CSV plus
a request manifest. Existing valid raw responses are reused, so interrupted runs
can be resumed safely.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
COORDINATES_FILE = PROJECT_ROOT / "data" / "raw" / "district_coordinates.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "nasa_power"
RAW_RESPONSE_DIR = OUTPUT_DIR / "responses"
COMBINED_FILE = OUTPUT_DIR / "bangladesh_64_districts_nasa_power_daily_2013_2025.csv"
MANIFEST_FILE = OUTPUT_DIR / "nasa_power_request_manifest.csv"
VALIDATION_FILE = OUTPUT_DIR / "nasa_power_validation.json"

BASE_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMETERS = (
    "T2M", "T2M_MIN", "T2M_MAX", "RH2M", "PRECTOTCORR",
    "ALLSKY_SFC_SW_DWN", "WS2M",
)
MISSING_VALUE = -999


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    # 2013 is required to construct complete cross-year Rabi windows for the
    # first 2014 harvest in the analytical panel.
    parser.add_argument("--start", default="20130101", help="Start date YYYYMMDD")
    parser.add_argument("--end", default="20251231", help="End date YYYYMMDD")
    parser.add_argument("--workers", type=int, default=3, choices=range(1, 6))
    parser.add_argument("--retries", type=int, default=4)
    parser.add_argument("--force", action="store_true", help="Redownload cached responses")
    return parser.parse_args()


def request_url(latitude: float, longitude: float, start: str, end: str) -> str:
    query = urlencode(
        {
            "parameters": ",".join(PARAMETERS),
            "community": "AG",
            "longitude": f"{longitude:.8f}",
            "latitude": f"{latitude:.8f}",
            "start": start,
            "end": end,
            "format": "JSON",
            "time-standard": "LST",
        }
    )
    return f"{BASE_URL}?{query}"


def response_path(district_key: str, start: str, end: str) -> Path:
    return RAW_RESPONSE_DIR / f"{district_key}_{start}_{end}.json"


def validate_payload(payload: dict) -> None:
    parameters = payload.get("properties", {}).get("parameter", {})
    missing = [name for name in PARAMETERS if name not in parameters]
    if missing:
        raise ValueError(f"NASA response lacks parameters: {', '.join(missing)}")
    lengths = {name: len(parameters[name]) for name in PARAMETERS}
    if len(set(lengths.values())) != 1:
        raise ValueError(f"NASA parameter lengths differ: {lengths}")


def fetch_one(row: dict, start: str, end: str, retries: int, force: bool) -> dict:
    district_key = str(row["district_key"])
    raw_path = response_path(district_key, start, end)
    url = request_url(float(row["latitude"]), float(row["longitude"]), start, end)

    if raw_path.exists() and not force:
        raw_bytes = raw_path.read_bytes()
        payload = json.loads(raw_bytes)
        validate_payload(payload)
        cache_status = "reused"
    else:
        last_error: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                request = Request(url, headers={"User-Agent": "BangladeshCropResearch/1.0"})
                with urlopen(request, timeout=180) as response:
                    raw_bytes = response.read()
                payload = json.loads(raw_bytes)
                validate_payload(payload)
                raw_path.write_bytes(raw_bytes)
                cache_status = "downloaded"
                break
            except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt == retries:
                    raise RuntimeError(f"{district_key}: {exc}") from exc
                time.sleep(min(2**attempt, 20))
        else:  # pragma: no cover
            raise RuntimeError(f"{district_key}: {last_error}")

    parameter_data = payload["properties"]["parameter"]
    dates = sorted(parameter_data[PARAMETERS[0]])
    records = []
    for date_key in dates:
        records.append(
            {
                "district": row["district"],
                "division": row["division"],
                "district_key": district_key,
                "longitude": float(row["longitude"]),
                "latitude": float(row["latitude"]),
                "date": datetime.strptime(date_key, "%Y%m%d").date().isoformat(),
                "year": int(date_key[:4]),
                "day_of_year": int(datetime.strptime(date_key, "%Y%m%d").strftime("%j")),
                "t2m_c": parameter_data["T2M"].get(date_key),
                "t2m_min_c": parameter_data["T2M_MIN"].get(date_key),
                "t2m_max_c": parameter_data["T2M_MAX"].get(date_key),
                "relative_humidity_pct": parameter_data["RH2M"].get(date_key),
                "precipitation_mm_day": parameter_data["PRECTOTCORR"].get(date_key),
                "solar_radiation_kwh_m2_day": parameter_data["ALLSKY_SFC_SW_DWN"].get(date_key),
                "wind_speed_m_s": parameter_data["WS2M"].get(date_key),
            }
        )

    missing_count = sum(
        value == MISSING_VALUE
        for record in records
        for value in (
            record["t2m_c"],
            record["t2m_min_c"],
            record["t2m_max_c"],
            record["relative_humidity_pct"],
            record["precipitation_mm_day"],
            record["solar_radiation_kwh_m2_day"],
            record["wind_speed_m_s"],
        )
    )
    return {
        "district_key": district_key,
        "records": records,
        "manifest": {
            "district": row["district"],
            "division": row["division"],
            "district_key": district_key,
            "longitude": float(row["longitude"]),
            "latitude": float(row["latitude"]),
            "start_date": start,
            "end_date": end,
            "parameters": ",".join(PARAMETERS),
            "community": "AG",
            "time_standard": "LST",
            "format": "JSON",
            "request_url": url,
            "response_file": raw_path.relative_to(PROJECT_ROOT).as_posix(),
            "response_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "daily_rows": len(records),
            "missing_parameter_values": missing_count,
            "cache_status": cache_status,
            "retrieved_utc": datetime.now(UTC).replace(microsecond=0).isoformat(),
        },
    }


def validate_combined(data: pd.DataFrame, coordinates: pd.DataFrame, start: str, end: str) -> dict:
    expected_days = len(pd.date_range(pd.to_datetime(start), pd.to_datetime(end), freq="D"))
    expected_rows = len(coordinates) * expected_days
    parameter_columns = [
        "t2m_c",
        "t2m_min_c",
        "t2m_max_c",
        "relative_humidity_pct",
        "precipitation_mm_day",
        "solar_radiation_kwh_m2_day",
        "wind_speed_m_s",
    ]
    missing_sentinel = int((data[parameter_columns] == MISSING_VALUE).sum().sum())
    missing_null = int(data[parameter_columns].isna().sum().sum())
    per_district = data.groupby("district_key")["date"].nunique()
    validation = {
        "generated_utc": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "source": "NASA POWER daily point API; MERRA-2 meteorology",
        "coordinate_source": COORDINATES_FILE.relative_to(PROJECT_ROOT).as_posix(),
        "start_date": start,
        "end_date": end,
        "parameters": list(PARAMETERS),
        "districts_expected": int(len(coordinates)),
        "districts_observed": int(data["district_key"].nunique()),
        "days_per_district_expected": expected_days,
        "minimum_days_per_district": int(per_district.min()),
        "maximum_days_per_district": int(per_district.max()),
        "rows_expected": expected_rows,
        "rows_observed": int(len(data)),
        "duplicate_district_dates": int(data.duplicated(["district_key", "date"]).sum()),
        "missing_sentinel_values": missing_sentinel,
        "missing_null_values": missing_null,
        "temperature_order_violations": int(
            ((data["t2m_c"] < data["t2m_min_c"]) | (data["t2m_c"] > data["t2m_max_c"])).sum()
        ),
    }
    validation["complete"] = all(
        [
            validation["districts_expected"] == validation["districts_observed"] == 64,
            validation["rows_expected"] == validation["rows_observed"],
            validation["minimum_days_per_district"] == expected_days,
            validation["maximum_days_per_district"] == expected_days,
            validation["duplicate_district_dates"] == 0,
            validation["missing_sentinel_values"] == 0,
            validation["missing_null_values"] == 0,
            validation["temperature_order_violations"] == 0,
        ]
    )
    return validation


def main() -> None:
    args = parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_RESPONSE_DIR.mkdir(parents=True, exist_ok=True)

    coordinates = pd.read_csv(COORDINATES_FILE)
    required = {"district", "division", "district_key", "longitude", "latitude"}
    absent = required.difference(coordinates.columns)
    if absent:
        raise ValueError(f"Coordinate file lacks columns: {sorted(absent)}")
    if len(coordinates) != 64 or coordinates["district_key"].nunique() != 64:
        raise ValueError("Coordinate file must contain exactly 64 unique districts")

    completed = []
    failures = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                fetch_one,
                row._asdict(),
                args.start,
                args.end,
                args.retries,
                args.force,
            ): row.district_key
            for row in coordinates.itertuples(index=False)
        }
        for number, future in enumerate(as_completed(futures), start=1):
            district_key = futures[future]
            try:
                item = future.result()
                completed.append(item)
                print(f"[{number:02d}/64] {district_key}: {len(item['records']):,} rows")
            except Exception as exc:  # continue to produce an explicit failure list
                failures.append({"district_key": district_key, "error": str(exc)})
                print(f"[{number:02d}/64] {district_key}: FAILED - {exc}")

    if failures:
        failure_file = OUTPUT_DIR / "nasa_power_download_failures.csv"
        pd.DataFrame(failures).to_csv(failure_file, index=False)
        raise RuntimeError(f"{len(failures)} district downloads failed; see {failure_file}")

    all_records = [record for item in completed for record in item["records"]]
    combined = pd.DataFrame(all_records).replace(MISSING_VALUE, pd.NA)
    combined = combined.sort_values(["district_key", "date"]).reset_index(drop=True)
    combined.to_csv(COMBINED_FILE, index=False)

    manifest = pd.DataFrame([item["manifest"] for item in completed])
    manifest = manifest.sort_values("district_key").reset_index(drop=True)
    manifest.to_csv(MANIFEST_FILE, index=False)

    validation = validate_combined(combined, coordinates, args.start, args.end)
    VALIDATION_FILE.write_text(json.dumps(validation, indent=2), encoding="utf-8")
    print(json.dumps(validation, indent=2))
    if not validation["complete"]:
        raise RuntimeError("NASA POWER validation failed")
    print(f"Saved: {COMBINED_FILE}")


if __name__ == "__main__":
    main()
