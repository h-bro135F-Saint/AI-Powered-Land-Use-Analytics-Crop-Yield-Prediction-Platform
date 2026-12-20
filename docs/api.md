# API

Interactive docs: `/docs` (Swagger) and `/redoc`. All analysis endpoints need
`Authorization: Bearer <token>` from `POST /api/auth/login`.

| Method | Path | Purpose |
|---|---|---|
| POST | /api/auth/register, /api/auth/login, /api/auth/logout | accounts and JWT |
| GET | /api/auth/me | current user |
| GET/POST/DELETE | /api/farms | farms |
| GET | /api/crops, /api/crops/{key} | crop catalogue with Kc, salinity and ranges |
| GET | /api/crops/regions | per-region defaults: elevation, SoilGrids topsoil, sources |
| POST | /api/crops/recommend | ranked crop suitability; optional `region`, soil fields default to the region's |
| POST | /api/water/estimate | FAO-56 water budget for a crop and planting date |
| GET | /api/yield/model | whether the yield model is trained, and its metrics |
| POST | /api/yield/predict | yield, interval and production |
| POST | /api/land/analyze | Sentinel-2 indices and land classes around a point |
| GET | /api/weather/historical, /api/weather/climatology | NASA POWER history and monthly normals |
| GET | /api/analyses, /api/analyses/{id} | saved analyses |
| GET | /api/reports/{id}/pdf | PDF report |
| POST | /api/reports/excel | Excel workbook for several analyses |
| GET | /api/dashboard/summary | dashboard figures |

Errors: 401 no/invalid token, 404 not yours or missing, 422 invalid input,
429 rate limit, 501 not in the MVP (forecasts), 503 data source unreachable or
model not trained.
