"""Extract verified district crop statistics from supplied BBS yearbook PDFs.

The parser reads only pre-registered total-crop tables and retains page-level
provenance. It never interpolates or invents missing observations.
"""

from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

import pandas as pd
import pdfplumber

from .settings import RAW_DIR

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = RAW_DIR / "bbs_yearbooks"
OUT_DIR = RAW_DIR / "bbs_extracted"
ACRE_TO_HA = 0.40468564224

BOOKS = {
    "14091496465c4fc49d5adc56c459f057.pdf": {
        "edition": 2018, "period": "2017-18", "harvest_year": 2018,
        "pages": {"aman_rice": 85, "boro_rice": 95, "wheat": 99, "maize": 114, "potato": 339},
    },
    "2e79c522-8c83-4044-9301-07c58b0f0ffa.pdf": {
        "edition": 2021, "period": "2020-21", "harvest_year": 2021,
        "pages": {"aman_rice": 88, "boro_rice": 98, "wheat": 101, "maize": 114, "potato": 392},
    },
    "85216bc379fa443e837ffac3052a45dc.pdf": {
        "edition": 2022, "period": "2021-22", "harvest_year": 2022,
        "pages": {"aman_rice": 88, "boro_rice": 98, "wheat": 101, "maize": 114, "potato": 392},
    },
    "d09f33a6167a46fd980e5797749de63d.pdf": {
        "edition": 2023, "period": "2022-23", "harvest_year": 2023,
        "pages": {"aman_rice": 89, "boro_rice": 99, "wheat": 102, "maize": 115, "potato": 393},
    },
    "58f325576f9a47cc91e7d227e336e40f.pdf": {
        "edition": 2024, "period": "2023-24", "harvest_year": 2024,
        "pages": {"aman_rice": 86, "boro_rice": 96, "wheat": 99, "maize": 112, "potato": 390},
    },
    "cfb80ec8-1c7f-4632-8a59-7649b6ac7ffe.pdf": {
        "edition": 2025, "period": "2024-25", "harvest_year": 2025,
        "pages": {"aman_rice": 87, "boro_rice": 97, "wheat": 100, "maize": 113, "potato": 395},
    },
}

LEGACY_BOOKS = {
    "bbs_yearbook_2015_official.pdf": {
        "edition": 2015,
        "pages": {"aman_rice": 84, "boro_rice": 94, "wheat": 98, "maize": 109, "potato": 338},
        "years": [2014, 2015],
        "periods": ["2013-14", "2014-15"],
        "maize_layout": "area_yield_production_two_years",
        "url": "https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-bbs/2024/12/f393ed9d22e94303ae27f41ff5ef05ad.pdf",
    },
    "bbs_yearbook_2017_official.pdf": {
        "edition": 2017,
        "pages": {"aman_rice": 85, "boro_rice": 95, "wheat": 99, "maize": 114, "potato": 343},
        "years": [2016, 2017],
        "periods": ["2015-16", "2016-17"],
        "maize_layout": "area_production_three_years_last_two",
        "url": "https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-bbs/2024/12/44df01e1fa7e442496cdc35cc9dae0ab.pdf",
    },
    "bbs_yearbook_2020_official.pdf": {
        "edition": 2020,
        "pages": {"aman_rice": 82, "boro_rice": 92, "wheat": 95, "maize": 108, "potato": 382},
        "years": [2019, 2020],
        "periods": ["2018-19", "2019-20"],
        "maize_layout": "area_production_three_years_last_two",
        "url": "https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-bbs/2024/12/4b0a4874dbbf461eb7aebb0a64348c1f.pdf",
    },
}

TABLE_LABELS = {
    "aman_rice": "Total Aman (Broadcast + Local Transplant + HYV)",
    "boro_rice": "Total Boro (Local + HYV + Hybrid)",
    "wheat": "Total Wheat",
    "maize": "Maize (Rabi + Kharif combined)",
    "potato": "Total Potato (Local + HYV)",
}

BBS_DISTRICT_KEYS = [
    "barguna", "barishal", "bhola", "jhalakathi", "patuakhali", "pirojpur",
    "bandarban", "brahmanbaria", "chandpur", "chattogram", "cumilla", "coxbazar",
    "feni", "khagrachhari", "lakshmipur", "noakhali", "rangamati", "dhaka",
    "faridpur", "gazipur", "gopalganj", "kishoreganj", "madaripur", "manikganj",
    "munshiganj", "narayanganj", "narsingdi", "rajbari", "shariatpur", "tangail",
    "bagerhat", "chuadanga", "jashore", "jhenaidah", "khulna", "kushtia",
    "magura", "meherpur", "narail", "satkhira", "jamalpur", "mymensingh",
    "netrokona", "sherpur", "bogura", "joypurhat", "naogaon", "natore",
    "chapainawabganj", "pabna", "rajshahi", "sirajganj", "dinajpur", "gaibandha",
    "kurigram", "lalmonirhat", "nilphamari", "panchagarh", "rangpur", "thakurgaon",
    "habiganj", "maulvibazar", "sunamganj", "sylhet",
]

DISTRICT_ALIASES = {
    "barisal": "barishal", "chittagong": "chattogram", "comilla": "cumilla",
    "chattagram": "chattogram", "chittagang": "chattogram",
    "coxsbazar": "coxbazar", "jessore": "jashore", "bogra": "bogura",
    "khagrachari": "khagrachhari",
    "gopalgonj": "gopalganj", "habigonj": "habiganj", "hobigonj": "habiganj",
    "jhalokati": "jhalakathi", "jhallokati": "jhalakathi", "jhalokathi": "jhalakathi",
    "kishoregonj": "kishoreganj", "kishorganj": "kishoreganj",
    "laksmipur": "lakshmipur", "laxmipur": "lakshmipur",
    "manikgonj": "manikganj", "munsigonj": "munshiganj",
    "mymenshing": "mymensingh", "narayangonj": "narayanganj",
    "nawabgonj": "chapainawabganj", "netrakona": "netrokona",
    "noagaon": "naogaon", "panchagar": "panchagarh", "sirajgonj": "sirajganj",
    "sunamgonj": "sunamganj", "tahkurgaon": "thakurgaon", "tangailregion": "tangail",
    "perojpur": "pirojpur", "mymensing": "mymensingh",
    "maulvibazar": "maulvibazar", "maulavibazar": "maulvibazar", "moulvibazar": "maulvibazar",
    "chapainawabganj": "chapainawabganj", "nawabganj": "chapainawabganj",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def clean_number(value: str) -> float:
    value = value.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))
    value = value.replace(",", "").replace(" ", "").strip()
    value = re.sub(r"[^0-9.\-]", "", value)
    value = re.sub(r"\.{2,}", ".", value)
    if value in {"", ".", "-"}:
        raise ValueError(f"Not numeric: {value!r}")
    return float(value)


def row_values(row):
    return [str(value).replace("\n", " ").strip() for value in row if value is not None and str(value).strip()]


def district_key_from_name(value: str) -> str:
    key = re.sub(r"[^a-z]", "", value.lower().replace("division", ""))
    key = DISTRICT_ALIASES.get(key, key)
    if key not in set(BBS_DISTRICT_KEYS):
        raise ValueError(f"Unrecognized BBS district name: {value!r} -> {key!r}")
    return key


def extract_two_pages(pdf, first_page: int, expected_numbers: int):
    records = []
    current = None
    current_page = None

    def finish():
        nonlocal current
        # BBS prints structural zero crop observations as dashes. These rows
        # contain a valid district identifier but no parseable numeric cells.
        if current and len(current["numbers"]) < expected_numbers \
                and (not current["numbers"] or all(number == 0 for number in current["numbers"])):
            current["numbers"].extend([0.0] * (expected_numbers - len(current["numbers"])))
        if current and len(current["numbers"]) >= expected_numbers:
            records.append(current)
        current = None

    for page_number in (first_page, first_page + 1):
        page = pdf.pages[page_number - 1]
        tables = page.extract_tables()
        if not tables:
            raise RuntimeError(f"No table found on PDF page {page_number}")
        for row in tables[0]:
            values = row_values(row)
            if not values:
                continue
            first = values[0].replace(" ", "")
            # One registered 2017 Boro cell is OCR-extracted as ``331`` for
            # district 31 (Netrokona); preserve the printed row via a narrow,
            # documented correction rather than dropping the observation.
            if first == "331" and values[1].strip().lower() == "netrokona":
                first = "31"
            is_district_start = (
                re.fullmatch(r"\d+", first)
                and 1 <= int(first) <= 64
                and len(values) >= 2
                and re.search(r"[A-Za-z]", values[1])
            )
            if is_district_start:
                finish()
                name = values[1].strip()
                if "division" in name.lower() or "divison" in name.lower() or "bangladesh" in name.lower():
                    continue
                current = {"district_number": int(first), "district": name, "numbers": [], "pdf_page": page_number}
                for value in values[2:]:
                    try:
                        current["numbers"].append(clean_number(value))
                    except ValueError:
                        if value.strip() in {"-", "–", "—"}:
                            current["numbers"].append(0.0)
                current_page = page_number
            elif current and len(current["numbers"]) < expected_numbers:
                for value in values:
                    try:
                        current["numbers"].append(clean_number(value))
                    except ValueError:
                        if value.strip() in {"-", "–", "—"}:
                            current["numbers"].append(0.0)
                current_page = page_number
        finish()
    return records


def extract_published_national(pdf, first_page: int, crop: str):
    """Read a printed national control row without assuming label position.

    BBS editions use both ``BANGLADESH`` and ``NATIONAL`` and sometimes place
    the label after the numeric cells. Tables can also spill onto a third PDF
    page, so the registered start page and following two pages are checked.
    """
    for page_number in range(first_page, min(first_page + 3, len(pdf.pages) + 1)):
        for table in pdf.pages[page_number - 1].extract_tables():
            for row in table:
                values = row_values(row)
                joined = " ".join(values).lower()
                if "banglades" not in joined and "national" not in joined:
                    continue
                numbers = []
                for value in values:
                    try:
                        numbers.append(clean_number(value))
                    except ValueError:
                        pass
                if crop == "maize" and len(numbers) >= 6:
                    return numbers[-2] * ACRE_TO_HA, numbers[-1]
                if crop != "maize" and len(numbers) >= 10:
                    return numbers[-4], numbers[-1]
    return None, None


def extract_published_national_numbers(pdf, first_page: int, expected_numbers: int):
    for page_number in range(first_page, min(first_page + 3, len(pdf.pages) + 1)):
        for table in pdf.pages[page_number - 1].extract_tables():
            for row in table:
                values = row_values(row)
                joined = " ".join(values).lower()
                if "banglades" not in joined and "national" not in joined:
                    continue
                numbers = []
                for value in values:
                    try:
                        numbers.append(clean_number(value))
                    except ValueError:
                        pass
                if len(numbers) >= expected_numbers:
                    return numbers[-expected_numbers:]
    return None


def extract_legacy_books(source_rows, published_controls):
    extracted = []
    for filename, book in LEGACY_BOOKS.items():
        path = SOURCE_DIR / filename
        checksum = sha256(path)
        source_rows.append({
            "source_file": filename,
            "yearbook_edition": book["edition"],
            "publisher": "Bangladesh Bureau of Statistics (BBS)",
            "sha256": checksum,
            "file_size_bytes": path.stat().st_size,
            "source_url": book["url"],
        })
        with pdfplumber.open(path) as pdf:
            for crop, page in book["pages"].items():
                expected_numbers = 6 if crop == "maize" else 10
                rows = extract_two_pages(pdf, page, expected_numbers)
                national = extract_published_national_numbers(pdf, page, expected_numbers)
                for row in rows:
                    division_key = re.sub(r"[^a-z]", "", row["district"].lower())
                    division_key = DISTRICT_ALIASES.get(division_key, division_key)
                    legacy_division_rows = {
                        (1, "barishal"), (2, "chattogram"), (3, "dhaka"), (4, "khulna"),
                        (5, "mymensingh"), (6, "rajshahi"), (7, "rangpur"), (8, "sylhet"),
                        # The 2015 book predates the Mymensingh Division split.
                        (5, "rajshahi"), (6, "rangpur"), (7, "sylhet"),
                    }
                    if crop == "maize" and (row["district_number"], division_key) in legacy_division_rows:
                        continue
                    district_key = district_key_from_name(row["district"])
                    values = row["numbers"][:expected_numbers]
                    for offset, (year, period) in enumerate(zip(book["years"], book["periods"])):
                        if crop != "maize":
                            group = values[offset * 5:(offset + 1) * 5]
                            area_acres, area_ha, _yield_maund_acre, reported_yield, production = group
                            original_area = area_ha
                            original_area_unit = "hectare"
                            if national:
                                national_group = national[offset * 5:(offset + 1) * 5]
                                published_controls[(year, crop)] = (
                                    national_group[1], national_group[4]
                                )
                        elif book["maize_layout"] == "area_yield_production_two_years":
                            group = values[offset * 3:(offset + 1) * 3]
                            area_acres, _yield_kg_acre, production = group
                            area_ha = area_acres * ACRE_TO_HA
                            reported_yield = None
                            original_area = area_acres
                            original_area_unit = "acre"
                            if national:
                                national_group = national[offset * 3:(offset + 1) * 3]
                                published_controls[(year, crop)] = (
                                    national_group[0] * ACRE_TO_HA, national_group[2]
                                )
                        else:
                            # These tables contain three area/production year pairs;
                            # the registered targets are the final two columns.
                            group = values[2 + offset * 2:4 + offset * 2]
                            area_acres, production = group
                            area_ha = area_acres * ACRE_TO_HA
                            reported_yield = None
                            original_area = area_acres
                            original_area_unit = "acre"
                            if national:
                                national_group = national[2 + offset * 2:4 + offset * 2]
                                published_controls[(year, crop)] = (
                                    national_group[0] * ACRE_TO_HA, national_group[1]
                                )
                        calculated_yield = production / area_ha if area_ha > 0 else None
                        extracted.append({
                            "district_number": BBS_DISTRICT_KEYS.index(district_key) + 1,
                            "district_source": row["district"],
                            "district_key": district_key,
                            "crop": crop,
                            "period": period,
                            "harvest_year": year,
                            "area_original": original_area,
                            "area_original_unit": original_area_unit,
                            "area_ha": area_ha,
                            "production_original": production,
                            "production_original_unit": "metric tonne",
                            "production_tonnes": production,
                            "reported_yield_t_ha": reported_yield,
                            "calculated_yield_t_ha": calculated_yield,
                            "source_organization": "Bangladesh Bureau of Statistics (BBS)",
                            "source_document": f"Yearbook of Agricultural Statistics-{book['edition']}",
                            "source_file": filename,
                            "source_sha256": checksum,
                            "source_table": TABLE_LABELS[crop],
                            "source_pdf_page": row["pdf_page"],
                            "extraction_method": "pdfplumber registered table extraction",
                            "verification_status": "machine_extracted_pending_reconciliation",
                        })
    return extracted


def run(force: bool = False):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cached_data = OUT_DIR / "bbs_district_crop_extracted.csv"
    cached_sources = OUT_DIR / "bbs_source_files.csv"
    if cached_data.exists() and cached_sources.exists() and not force:
        return pd.read_csv(cached_data), pd.read_csv(cached_sources)
    registered_files = [*BOOKS, *LEGACY_BOOKS]
    missing_pdfs = [filename for filename in registered_files if not (SOURCE_DIR / filename).exists()]
    if missing_pdfs:
        if cached_data.exists() and cached_sources.exists():
            return pd.read_csv(cached_data), pd.read_csv(cached_sources)
        raise FileNotFoundError(
            "BBS source PDFs are unavailable and no cached verified extraction exists: "
            + ", ".join(missing_pdfs)
        )
    extracted = []
    source_rows = []
    published_controls = {}
    for filename, book in BOOKS.items():
        path = SOURCE_DIR / filename
        checksum = sha256(path)
        source_rows.append({
            "source_file": filename, "yearbook_edition": book["edition"],
            "publisher": "Bangladesh Bureau of Statistics (BBS)",
            "sha256": checksum, "file_size_bytes": path.stat().st_size,
            "source_url": "user-supplied official BBS yearbook PDF",
        })
        with pdfplumber.open(path) as pdf:
            for crop, page in book["pages"].items():
                expected_numbers = 6 if crop == "maize" else 10
                rows = extract_two_pages(pdf, page, expected_numbers)
                published_controls[(book["harvest_year"], crop)] = extract_published_national(
                    pdf, page, crop
                )
                for row in rows:
                    numbers = row["numbers"][:expected_numbers]
                    if crop == "maize":
                        area_acres, production = numbers[-2:]
                        area_ha = area_acres * ACRE_TO_HA
                        reported_yield = None
                        original_area_unit = "acre"
                    else:
                        latest = numbers[-5:]
                        area_acres, area_ha, _yield_maund_acre, reported_yield, production = latest
                        original_area_unit = "hectare"
                    calculated_yield = production / area_ha if area_ha > 0 else None
                    extracted.append({
                        "district_number": row["district_number"], "district_source": row["district"],
                        "crop": crop, "period": book["period"], "harvest_year": book["harvest_year"],
                        "area_original": area_acres if crop == "maize" else area_ha,
                        "area_original_unit": original_area_unit, "area_ha": area_ha,
                        "production_original": production, "production_original_unit": "metric tonne",
                        "production_tonnes": production, "reported_yield_t_ha": reported_yield,
                        "calculated_yield_t_ha": calculated_yield,
                        "source_organization": "Bangladesh Bureau of Statistics (BBS)",
                        "source_document": f"Yearbook of Agricultural Statistics-{book['edition']}",
                        "source_file": filename, "source_sha256": checksum,
                        "source_table": TABLE_LABELS[crop], "source_pdf_page": row["pdf_page"],
                        "extraction_method": "pdfplumber registered table extraction",
                        "verification_status": "machine_extracted_pending_reconciliation",
                    })

    extracted.extend(extract_legacy_books(source_rows, published_controls))

    frame = pd.DataFrame(extracted).sort_values(["harvest_year", "crop", "district_number"])
    # In the 2018 maize table, division totals are printed with division sequence
    # numbers and without the word "Division". These eight rows are not districts.
    division_rows_2018 = {
        (1, "barishal"), (2, "chattogram"), (3, "dhaka"), (4, "khulna"),
        (5, "mymensing"), (6, "rajshahi"), (7, "rangpur"), (8, "sylhet"),
    }
    reject = frame.apply(
        lambda row: row.harvest_year == 2018 and row.crop == "maize"
        and (row.district_number, str(row.district_source).lower().strip()) in division_rows_2018,
        axis=1,
    )
    frame = frame[~reject].copy()
    frame["district_key"] = frame["district_key"].fillna(
        frame["district_number"].map(
            {number: key for number, key in enumerate(BBS_DISTRICT_KEYS, start=1)}
        )
    )
    sources = pd.DataFrame(source_rows).sort_values("yearbook_edition")
    control_rows = []
    for (year, crop), group in frame.groupby(["harvest_year", "crop"]):
        published_area, published_production = published_controls[(year, crop)]
        area_sum = float(group["area_ha"].sum())
        production_sum = float(group["production_tonnes"].sum())
        control_rows.append({
            "harvest_year": year, "crop": crop, "district_rows": len(group),
            "district_area_sum_ha": area_sum, "published_national_area_ha": published_area,
            "area_difference_pct": 100 * (area_sum - published_area) / published_area if published_area else None,
            "district_production_sum_t": production_sum,
            "published_national_production_t": published_production,
            "production_difference_pct": 100 * (production_sum - published_production) / published_production if published_production else None,
        })
    controls = pd.DataFrame(control_rows)
    controls["reconciliation_status"] = (
        controls["district_rows"].eq(64)
        & controls["area_difference_pct"].abs().le(0.5)
        & controls["production_difference_pct"].abs().le(0.5)
    ).map({True: "PASS", False: "REVIEW"})
    status_lookup = controls.set_index(["harvest_year", "crop"])["reconciliation_status"]
    frame["verification_status"] = [
        "national_total_reconciled" if status_lookup.loc[(year, crop)] == "PASS"
        else "source_table_requires_review"
        for year, crop in zip(frame["harvest_year"], frame["crop"])
    ]
    frame.to_csv(OUT_DIR / "bbs_district_crop_extracted.csv", index=False)
    sources.to_csv(OUT_DIR / "bbs_source_files.csv", index=False)
    controls.to_csv(OUT_DIR / "bbs_national_reconciliation.csv", index=False)
    return frame, sources


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Re-extract registered BBS PDFs")
    args = parser.parse_args()
    data, files = run(force=args.force)
    print(data.groupby(["harvest_year", "crop"]).size().unstack(fill_value=0))
