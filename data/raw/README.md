# Raw source archive

- `bbs_yearbooks/`: nine official BBS Yearbook PDFs used for 2014–2025.
- `bbs_extracted/`: row-level extraction, source register and 60 reconciliation controls.
- `barc/`: five zoning spreadsheets, five maps, five calendars and validation.
- `nasa_power/`: 64 original JSON responses, exact request manifest, combined
  2013–2025 daily CSV and validation.
- `soilgrids_250m/`: 72 WCS coverages, request manifest, long/wide derived tables and validation.
- `district_coordinates.csv`: canonical 64-district names, divisions and centroids.
- legacy prepared tables and workbook are retained for audit comparison but are not
  used where direct official BBS extraction supersedes them.

Do not edit raw observations to improve model scores. Re-run deterministic scripts
to create `data/processed/`. Source discrepancies must remain flagged.
