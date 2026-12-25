# Sources and provenance

Updated: 8 October 2026.

## BBS agricultural statistics

Official Yearbooks of Agricultural Statistics 2015, 2017, 2018, 2020, 2021,
2022, 2023, 2024 and 2025 are archived in `data/raw/bbs_yearbooks/`. Registered
table pages provide total Aman, total Boro, wheat, maize and potato for harvest
years 2014–2025. Each extracted row retains source document, file hash, table,
PDF page, original unit, standardized value and verification status. Source-level
files are in `data/raw/bbs_extracted/`.

The 60 national controls yield 55 PASS and five REVIEW at the declared 0.5%
tolerance. REVIEW means retained exactly for transparent investigation, not silently
adjusted. It applies to 2019 potato, 2022 wheat, 2023 maize, 2024 maize and 2025 wheat.

## BARC suitability and crop calendars

`data/raw/barc/` contains five zoning spreadsheets, five map images and five
BARC/AFACI calendar images with SHA-256 hashes. Validation confirms the same 466
district-upazila keys, 64 districts, no missing values and no duplicate keys across
crop spreadsheets. The calendars are national generalized crop windows, not
district-specific phenology.

Official entry point: <https://apps.barc.gov.bd/cropzoning/homes/downloads/1>

## NASA POWER weather

The archived NASA POWER daily point requests cover 1 January 2013 through 31
December 2025 for 64 district centroids and seven parameters: T2M, T2M_MIN,
T2M_MAX, RH2M, PRECTOTCORR, ALLSKY_SFC_SW_DWN and WS2M. Exact URLs, response
JSON, hashes and validation are retained. The combined file has 303,872 rows,
zero missing values and zero duplicate district-dates.

Documentation: <https://power.larc.nasa.gov/docs/services/api/temporal/daily/>

These are gridded reanalysis/remote-sensing estimates at point coordinates, not 64
independent Bangladesh Meteorological Department stations.

## SoilGrids

Official WCS GeoTIFF coverages are archived for pH, total nitrogen, soil organic
carbon, sand, silt and clay; depths 0–5, 5–15 and 15–30 cm; and mean, Q05, Q50 and
Q95 statistics. Request URLs, hashes, conversion factors and nearest-valid-cell
distances are retained. Models use the depth-weighted 0–30 cm mean.

Documentation: <https://docs.isric.org/globaldata/soilgrids/> and
<https://docs.isric.org/globaldata/soilgrids/wcs.html>

## Other claimed sources

AgriClimateBD is excluded from the canonical models because the complete source
package and row-level data dictionary are not archived. SRDI and BMD measurements
were allowed alternatives in the proposal but are not required to reproduce the
implemented canonical dataset. District coordinates are supplied as GADM-derived
centroids, but the original centroid-generation script is not archived; this remains
partial provenance.

## Provenance matrix

| Component | Original files | Row/request lineage | Status |
| --- | --- | --- | --- |
| BBS 2014–2025 panel | 9 official PDFs | Page, table, units, hash, control | Verified with 5 flagged controls |
| BARC suitability | 5 spreadsheets + maps | File hashes and validation | Verified supplied files |
| BARC calendars | 5 images | File hashes; windows declared in code | Verified national windows |
| NASA POWER | 64 JSON responses | URL, parameters, hash, validation | Verified 2013–2025 archive |
| SoilGrids | 72 WCS coverages | URL, GeoTIFF hash, conversion, interval | Verified centroid estimates |
| GADM centroids | Coordinate table | Generation script absent | Partial |
| AgriClimateBD | No complete archive | Not used | Excluded |

See `data/processed/variable_dictionary.csv` and
`data/processed/dataset_manifest.json` for machine-readable details.
