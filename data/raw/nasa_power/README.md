# NASA POWER Bangladesh district weather archive

## Canonical coverage

- 64 Bangladesh district centroids
- 1 January 2013 through 31 December 2025 (4,748 days)
- Daily, LST, Agroclimatology community
- 303,872 district-day rows
- Zero duplicate keys, missing values or temperature-order violations

| NASA code | Output column | Unit |
| --- | --- | --- |
| T2M | t2m_c | °C |
| T2M_MIN | t2m_min_c | °C |
| T2M_MAX | t2m_max_c | °C |
| RH2M | relative_humidity_pct | % |
| PRECTOTCORR | precipitation_mm_day | mm/day |
| ALLSKY_SFC_SW_DWN | solar_radiation_kwh_m2_day | kWh/m²/day |
| WS2M | wind_speed_m_s | m/s |

`responses/` contains the 64 canonical 2013–2025 JSON responses. The exact URLs,
hashes and row counts are in `nasa_power_request_manifest.csv`.
`legacy_2014_archive/` retains the superseded five-parameter archive for audit only;
it is not used by research v2.

NASA POWER values are gridded estimates at centroid points, not district averages
or independent ground stations. Observed target-season values support retrospective
hindcasts, not genuine future-weather forecasts.
