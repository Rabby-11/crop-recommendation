"""Download and validate SoilGrids 2.0 soil properties for 64 Bangladesh districts.

The official SoilGrids REST API is currently paused.  This script therefore
uses ISRIC's documented WCS 2.0.1 service, archives the source GeoTIFF
coverages, samples the project's GADM-derived district centroids, converts
native mapped units to conventional units, and records 90% prediction
intervals.  Existing valid rasters are reused so interrupted runs can resume.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
COORDINATES_FILE = PROJECT_ROOT / "data" / "raw" / "district_coordinates.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "soilgrids_250m"
RASTER_DIR = OUTPUT_DIR / "coverages"
LONG_FILE = OUTPUT_DIR / "bangladesh_64_districts_soilgrids_long.csv"
WIDE_FILE = OUTPUT_DIR / "bangladesh_64_districts_soilgrids_0_30cm.csv"
MANIFEST_FILE = OUTPUT_DIR / "soilgrids_request_manifest.csv"
VALIDATION_FILE = OUTPUT_DIR / "soilgrids_validation.json"

BASE_URL = "https://maps.isric.org/mapserv"
WCS_VERSION = "2.0.1"
BOUNDING_BOX = {"west": 87.5, "south": 20.5, "east": 93.0, "north": 27.0}
DEPTHS = ("0-5cm", "5-15cm", "15-30cm")
DEPTH_WEIGHTS = {"0-5cm": 5.0, "5-15cm": 10.0, "15-30cm": 15.0}
QUANTILES = ("mean", "Q0.5", "Q0.05", "Q0.95")

# factor converts SoilGrids mapped integer units to the conventional unit.
PROPERTIES = {
    "phh2o": ("Soil pH in water", "pH", 0.1),
    "nitrogen": ("Total nitrogen", "g/kg", 0.01),
    "soc": ("Soil organic carbon", "g/kg", 0.1),
    "sand": ("Sand", "%", 0.1),
    "silt": ("Silt", "%", 0.1),
    "clay": ("Clay", "%", 0.1),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 6))
    parser.add_argument("--retries", type=int, default=4)
    parser.add_argument("--force", action="store_true", help="Redownload cached rasters")
    return parser.parse_args()


def coverage_id(property_id: str, depth: str, quantile: str) -> str:
    return f"{property_id}_{depth}_{quantile}"


def request_url(property_id: str, depth: str, quantile: str) -> str:
    bbox = BOUNDING_BOX
    query = [
        ("map", f"/map/{property_id}.map"),
        ("SERVICE", "WCS"),
        ("VERSION", WCS_VERSION),
        ("REQUEST", "GetCoverage"),
        ("COVERAGEID", coverage_id(property_id, depth, quantile)),
        ("SUBSETTINGCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
        ("SUBSET", f"Long({bbox['west']},{bbox['east']})"),
        ("SUBSET", f"Lat({bbox['south']},{bbox['north']})"),
        ("OUTPUTCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
        ("FORMAT", "image/tiff"),
    ]
    return f"{BASE_URL}?{urlencode(query)}"


def raster_path(property_id: str, depth: str, quantile: str) -> Path:
    safe_quantile = quantile.replace(".", "_")
    return RASTER_DIR / f"{property_id}_{depth}_{safe_quantile}.tif"


def validate_raster(path: Path) -> dict:
    with Image.open(path) as image:
        width, height = image.size
        scale = image.tag_v2.get(33550)
        tiepoint = image.tag_v2.get(33922)
        geokeys = image.tag_v2.get(34735)
        if image.mode not in {"I", "I;16", "I;16L", "I;16B"}:
            raise ValueError(f"Unexpected TIFF mode {image.mode}")
        if width < 2000 or height < 2000:
            raise ValueError(f"Unexpected raster dimensions {width}x{height}")
        if not scale or not tiepoint or not geokeys:
            raise ValueError("GeoTIFF lacks georeferencing tags")
        return {
            "width": width,
            "height": height,
            "pixel_size_x_degrees": float(scale[0]),
            "pixel_size_y_degrees": float(scale[1]),
            "origin_longitude": float(tiepoint[3]),
            "origin_latitude": float(tiepoint[4]),
        }


def fetch_one(property_id: str, depth: str, quantile: str, retries: int, force: bool) -> dict:
    path = raster_path(property_id, depth, quantile)
    url = request_url(property_id, depth, quantile)
    if path.exists() and not force:
        raw_bytes = path.read_bytes()
        metadata = validate_raster(path)
        cache_status = "reused"
    else:
        last_error: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                request = Request(url, headers={"User-Agent": "BangladeshCropResearch/1.0"})
                with urlopen(request, timeout=240) as response:
                    raw_bytes = response.read()
                    content_type = response.headers.get("Content-Type", "")
                if "tiff" not in content_type.lower() or not raw_bytes.startswith((b"II*", b"MM\x00*")):
                    raise ValueError(f"Unexpected response type: {content_type}")
                path.write_bytes(raw_bytes)
                metadata = validate_raster(path)
                cache_status = "downloaded"
                break
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
                last_error = exc
                path.unlink(missing_ok=True)
                if attempt == retries:
                    raise RuntimeError(f"{coverage_id(property_id, depth, quantile)}: {exc}") from exc
                time.sleep(min(2**attempt, 20))
        else:  # pragma: no cover
            raise RuntimeError(str(last_error))

    return {
        "property_id": property_id,
        "depth": depth,
        "quantile": quantile,
        "coverage_id": coverage_id(property_id, depth, quantile),
        "request_url": url,
        "response_file": path.relative_to(PROJECT_ROOT).as_posix(),
        "response_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "response_bytes": len(raw_bytes),
        "cache_status": cache_status,
        "retrieved_utc": datetime.now(UTC).replace(microsecond=0).isoformat(),
        **metadata,
    }


def sample_all_coordinates(path: Path, coordinates: pd.DataFrame) -> dict[str, int]:
    """Open one coverage once and sample every district point from it."""
    with Image.open(path) as image:
        scale = image.tag_v2[33550]
        tiepoint = image.tag_v2[33922]
        origin_x, origin_y = float(tiepoint[3]), float(tiepoint[4])
        pixels = image.load()
        samples = {}
        for district in coordinates.itertuples(index=False):
            sample_longitude = float(getattr(district, "sampling_longitude", district.longitude))
            sample_latitude = float(getattr(district, "sampling_latitude", district.latitude))
            col = math.floor((sample_longitude - origin_x) / float(scale[0]))
            row = math.floor((origin_y - sample_latitude) / float(scale[1]))
            if not (0 <= col < image.width and 0 <= row < image.height):
                raise ValueError(
                    f"Point ({district.longitude}, {district.latitude}) falls outside {path.name}"
                )
            samples[district.district_key] = int(pixels[col, row])
        return samples


def haversine_km(longitude_1: float, latitude_1: float, longitude_2: float, latitude_2: float) -> float:
    radius_km = 6371.0088
    phi_1, phi_2 = math.radians(latitude_1), math.radians(latitude_2)
    delta_phi = math.radians(latitude_2 - latitude_1)
    delta_lambda = math.radians(longitude_2 - longitude_1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi_1) * math.cos(phi_2) * math.sin(delta_lambda / 2) ** 2
    )
    return radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def resolve_sampling_locations(coordinates: pd.DataFrame, maximum_radius_pixels: int = 40) -> pd.DataFrame:
    """Move a centroid on a no-data cell to the nearest valid SoilGrids cell."""
    resolved = coordinates.copy()
    resolved["sampling_longitude"] = resolved["longitude"]
    resolved["sampling_latitude"] = resolved["latitude"]
    resolved["sampling_distance_km"] = 0.0
    resolved["sampling_location_method"] = "district_centroid_cell"
    reference = raster_path("phh2o", "0-5cm", "mean")
    with Image.open(reference) as image:
        pixels = image.load()
        scale_x, scale_y = image.tag_v2[33550][:2]
        origin_x, origin_y = image.tag_v2[33922][3:5]
        for index, district in resolved.iterrows():
            longitude, latitude = float(district["longitude"]), float(district["latitude"])
            center_col = math.floor((longitude - origin_x) / scale_x)
            center_row = math.floor((origin_y - latitude) / scale_y)
            if int(pixels[center_col, center_row]) > 0:
                continue

            nearest = None
            for radius in range(1, maximum_radius_pixels + 1):
                candidates = []
                for delta_col in range(-radius, radius + 1):
                    candidates.extend(
                        [(center_col + delta_col, center_row - radius), (center_col + delta_col, center_row + radius)]
                    )
                for delta_row in range(-radius + 1, radius):
                    candidates.extend(
                        [(center_col - radius, center_row + delta_row), (center_col + radius, center_row + delta_row)]
                    )
                for col, row in candidates:
                    if not (0 <= col < image.width and 0 <= row < image.height):
                        continue
                    if int(pixels[col, row]) <= 0:
                        continue
                    sample_longitude = origin_x + (col + 0.5) * scale_x
                    sample_latitude = origin_y - (row + 0.5) * scale_y
                    distance = haversine_km(longitude, latitude, sample_longitude, sample_latitude)
                    if nearest is None or distance < nearest[0]:
                        nearest = (distance, sample_longitude, sample_latitude)
                if nearest is not None:
                    break
            if nearest is None:
                raise ValueError(f"No valid SoilGrids land cell near {district['district']}")
            resolved.loc[index, "sampling_distance_km"] = nearest[0]
            resolved.loc[index, "sampling_longitude"] = nearest[1]
            resolved.loc[index, "sampling_latitude"] = nearest[2]
            resolved.loc[index, "sampling_location_method"] = "nearest_valid_cell_to_centroid"
    return resolved


def build_long_table(coordinates: pd.DataFrame) -> pd.DataFrame:
    sampled = {}
    for property_id in PROPERTIES:
        for depth in DEPTHS:
            for quantile in QUANTILES:
                sampled[(property_id, depth, quantile)] = sample_all_coordinates(
                    raster_path(property_id, depth, quantile), coordinates
                )

    rows = []
    for district in coordinates.itertuples(index=False):
        for property_id, (property_name, unit, factor) in PROPERTIES.items():
            for depth in DEPTHS:
                raw = {
                    quantile: sampled[(property_id, depth, quantile)][district.district_key]
                    for quantile in QUANTILES
                }
                converted = {key: value * factor for key, value in raw.items()}
                median = converted["Q0.5"]
                interval_width = converted["Q0.95"] - converted["Q0.05"]
                rows.append(
                    {
                        "district": district.district,
                        "division": district.division,
                        "district_key": district.district_key,
                        "longitude": district.longitude,
                        "latitude": district.latitude,
                        "sampling_longitude": district.sampling_longitude,
                        "sampling_latitude": district.sampling_latitude,
                        "sampling_distance_km": district.sampling_distance_km,
                        "sampling_location_method": district.sampling_location_method,
                        "property_id": property_id,
                        "property_name": property_name,
                        "depth_cm": depth.replace("cm", ""),
                        "unit": unit,
                        "conversion_factor_from_mapped_unit": factor,
                        "mean": converted["mean"],
                        "median_q50": median,
                        "lower_q05": converted["Q0.05"],
                        "upper_q95": converted["Q0.95"],
                        "prediction_interval_90_width": interval_width,
                        "relative_uncertainty": interval_width / median if median else pd.NA,
                        "spatial_method": "SoilGrids 250 m cell at GADM district polygon centroid",
                    }
                )
    return pd.DataFrame(rows)


def build_wide_table(long_data: pd.DataFrame, coordinates: pd.DataFrame) -> pd.DataFrame:
    wide = coordinates.copy()
    stat_map = {
        "mean": "mean",
        "median_q50": "q50",
        "lower_q05": "q05",
        "upper_q95": "q95",
    }
    for property_id in PROPERTIES:
        for depth in DEPTHS:
            depth_key = depth.replace("-", "_").replace("cm", "cm")
            subset = long_data[
                (long_data["property_id"] == property_id) & (long_data["depth_cm"] == depth.replace("cm", ""))
            ].set_index("district_key")
            for source_column, suffix in stat_map.items():
                mapping = subset[source_column]
                wide[f"{property_id}_{depth_key}_{suffix}"] = wide["district_key"].map(mapping)

        property_rows = long_data[long_data["property_id"] == property_id]
        for source_column, suffix in stat_map.items():
            weighted = (
                property_rows.assign(
                    weighted_value=property_rows.apply(
                        lambda row: row[source_column] * DEPTH_WEIGHTS[f"{row['depth_cm']}cm"], axis=1
                    )
                )
                .groupby("district_key")["weighted_value"]
                .sum()
                / sum(DEPTH_WEIGHTS.values())
            )
            wide[f"{property_id}_0_30cm_weighted_{suffix}"] = wide["district_key"].map(weighted)

    # Research-model aliases use the depth-weighted expected value.
    wide["soil_ph_h2o"] = wide["phh2o_0_30cm_weighted_mean"]
    wide["soil_nitrogen_g_kg"] = wide["nitrogen_0_30cm_weighted_mean"]
    wide["soil_organic_carbon_g_kg"] = wide["soc_0_30cm_weighted_mean"]
    wide["sand_pct"] = wide["sand_0_30cm_weighted_mean"]
    wide["silt_pct"] = wide["silt_0_30cm_weighted_mean"]
    wide["clay_pct"] = wide["clay_0_30cm_weighted_mean"]
    return wide


def main() -> None:
    args = parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    RASTER_DIR.mkdir(parents=True, exist_ok=True)

    coordinates = pd.read_csv(COORDINATES_FILE)
    required = {"district", "division", "district_key", "longitude", "latitude"}
    if required.difference(coordinates.columns):
        raise ValueError(f"Coordinate file lacks {sorted(required.difference(coordinates.columns))}")
    if len(coordinates) != 64 or coordinates["district_key"].nunique() != 64:
        raise ValueError("Coordinate file must contain exactly 64 unique districts")
    inside = (
        coordinates["longitude"].between(BOUNDING_BOX["west"], BOUNDING_BOX["east"])
        & coordinates["latitude"].between(BOUNDING_BOX["south"], BOUNDING_BOX["north"])
    )
    if not inside.all():
        raise ValueError("At least one district coordinate falls outside the download extent")

    jobs = [
        (property_id, depth, quantile)
        for property_id in PROPERTIES
        for depth in DEPTHS
        for quantile in QUANTILES
    ]
    completed, failures = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(fetch_one, *job, args.retries, args.force): job
            for job in jobs
        }
        for number, future in enumerate(as_completed(futures), start=1):
            job = futures[future]
            try:
                item = future.result()
                completed.append(item)
                print(f"[{number:02d}/{len(jobs)}] {item['coverage_id']}: {item['cache_status']}")
            except Exception as exc:
                failures.append({"coverage_id": coverage_id(*job), "error": str(exc)})
                print(f"[{number:02d}/{len(jobs)}] {coverage_id(*job)}: FAILED - {exc}")

    if failures:
        pd.DataFrame(failures).to_csv(OUTPUT_DIR / "soilgrids_download_failures.csv", index=False)
        raise RuntimeError(f"{len(failures)} SoilGrids downloads failed")

    manifest = pd.DataFrame(completed).sort_values(["property_id", "depth", "quantile"])
    manifest.to_csv(MANIFEST_FILE, index=False)
    sampling_locations = resolve_sampling_locations(coordinates)
    long_data = build_long_table(sampling_locations)
    long_data.to_csv(LONG_FILE, index=False)
    wide_data = build_wide_table(long_data, sampling_locations)
    wide_data.to_csv(WIDE_FILE, index=False)

    texture_sum = wide_data[["sand_pct", "silt_pct", "clay_pct"]].sum(axis=1)
    validation = {
        "generated_utc": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "source": "ISRIC SoilGrids 2.0 official WCS 2.0.1",
        "license": "CC-BY 4.0",
        "spatial_resolution": "250 m",
        "coordinate_source": COORDINATES_FILE.relative_to(PROJECT_ROOT).as_posix(),
        "sampling_method": "Grid cell containing each GADM district polygon centroid",
        "no_data_fallback": "Nearest valid SoilGrids cell when a centroid falls on the water/no-data mask",
        "properties": list(PROPERTIES),
        "depths": list(DEPTHS),
        "prediction_statistics": list(QUANTILES),
        "districts_expected": 64,
        "districts_observed": int(long_data["district_key"].nunique()),
        "coverages_expected": len(jobs),
        "coverages_observed": int(len(manifest)),
        "long_rows_expected": 64 * len(PROPERTIES) * len(DEPTHS),
        "long_rows_observed": int(len(long_data)),
        "duplicate_long_keys": int(long_data.duplicated(["district_key", "property_id", "depth_cm"]).sum()),
        "missing_prediction_values": int(
            long_data[["mean", "median_q50", "lower_q05", "upper_q95"]].isna().sum().sum()
        ),
        "invalid_interval_order": int(
            ((long_data["lower_q05"] > long_data["median_q50"]) | (long_data["median_q50"] > long_data["upper_q95"])).sum()
        ),
        "districts_using_nearest_valid_cell": int(
            (sampling_locations["sampling_location_method"] == "nearest_valid_cell_to_centroid").sum()
        ),
        "maximum_sampling_distance_km": float(sampling_locations["sampling_distance_km"].max()),
        "texture_fraction_sum_min_pct": float(texture_sum.min()),
        "texture_fraction_sum_max_pct": float(texture_sum.max()),
        "texture_fraction_sum_outside_99_101_pct": int((~texture_sum.between(99.0, 101.0)).sum()),
    }
    validation["complete"] = all(
        [
            validation["districts_observed"] == validation["districts_expected"],
            validation["coverages_observed"] == validation["coverages_expected"],
            validation["long_rows_observed"] == validation["long_rows_expected"],
            validation["duplicate_long_keys"] == 0,
            validation["missing_prediction_values"] == 0,
            validation["invalid_interval_order"] == 0,
            validation["maximum_sampling_distance_km"] <= 5.0,
            validation["texture_fraction_sum_outside_99_101_pct"] == 0,
        ]
    )
    VALIDATION_FILE.write_text(json.dumps(validation, indent=2), encoding="utf-8")
    print(json.dumps(validation, indent=2))
    if not validation["complete"]:
        raise RuntimeError(f"SoilGrids validation failed; see {VALIDATION_FILE}")


if __name__ == "__main__":
    main()
