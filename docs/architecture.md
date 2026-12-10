# Architecture

```
React (Vite, Tailwind, Leaflet)  ──HTTP/JSON──▶  FastAPI
                                                   ├─ api/        routes, auth dependencies
                                                   ├─ services/   water (FAO-56), suitability, weather (NASA POWER),
                                                   │              land (Sentinel-2 STAC), yield_service, reports
                                                   ├─ ml/         feature contract shared with training
                                                   └─ database/   SQLAlchemy → PostgreSQL + PostGIS (SQLite in dev)
machine-learning/  fetch scripts → data/raw → train.py → saved_models/ (loaded by yield_service)
```

* External data is fetched on demand and cached under `data/raw/` so repeated
  requests for the same point and period do not hit NASA POWER again.
* Every analysis is stored with its inputs, outputs and model version
  (`analyses` table), which is what reports are built from.
* Long-running work: a single-point Sentinel-2 read takes seconds and runs in the
  request. Larger areas should move to a background worker (planned).
