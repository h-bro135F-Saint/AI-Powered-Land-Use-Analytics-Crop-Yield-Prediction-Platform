# TerraYeld 2

AI-powered land use analytics and crop yield prediction for Saudi Arabia.
Pilot region: **Al-Qassim**.

TerraYeld 2 combines open satellite, weather and agricultural statistics with
published agronomic methods to answer five questions about a piece of land:
is it suitable, which crops fit, how much could it produce, how much water will
the crop need, and what could limit production.

**Live:** https://terrayeld-2.vercel.app · **User guide (EN/AR):** `/help` in the app,
source in [frontend/src/guide](frontend/src/guide) · **Demo login:** demo.farmer@terrayeld.app /
TerraDemo2026 (or the "Try the demo account" button) · Launch check: [docs/launch-review.md](docs/launch-review.md)

> Estimates are decision support. They carry uncertainty, come from open data
> and are not a certified soil or yield assessment.

## What works today (MVP)

| Feature | How | Status |
|---|---|---|
| Water requirement | FAO-56 Penman-Monteith ET0 on NASA POWER daily weather, Kc curves from FAO-56 | Working, tested against FAO-56 examples |
| Crop recommendation | Rule-based suitability: water need, Maas-Hoffman salinity response, temperature, pH, texture | Working (rule-based; see why below) |
| Yield prediction | Ensemble (ridge, Huber, gradient boosting) predicting the change from last season's FAOSTAT yield, conformal intervals | Trained; beats last year's yield on held-out 2016+ seasons (see EVALUATION.md) |
| Land analysis | Sentinel-2 L2A via Earth Search STAC, NDVI/NDWI/NDBI, rule-based classes | Working with network access |
| Reports | PDF (ReportLab) per analysis, Excel workbook for several | Working |
| Auth | JWT, bcrypt passwords, roles | Working |

Crops in the pilot: wheat, barley, tomato, potato, onion, alfalfa, date palm.

### Honest data limits
* **Yield** targets are FAOSTAT national yields for Saudi Arabia and 15 arid or
  semi-arid peer countries. The model predicts a regional-level expectation for
  a season's climate, never a field measurement, and always returns an interval.
  It refuses to answer (HTTP 503) until it has been trained on the real data.
* **Crop recommendation** is rule-based because no open dataset links Saudi
  field conditions to crop outcomes. Training a classifier on unrelated data
  (for example the Indian Kaggle dataset) would look precise and be wrong here.
* **Land classes** come from index thresholds, so irrigated crops vs natural
  vegetation and bare farmland vs desert cannot be separated yet.

See [machine-learning/README.md](machine-learning/README.md) and
[docs/models.md](docs/models.md).

## Repository layout

```
backend/            FastAPI app (api, core, database, models, schemas, services, ml) + tests
frontend/           React + Tailwind + Leaflet dashboard (see frontend/README.md)
machine-learning/   data fetch scripts, training pipelines, saved models, evaluation
data/               raw / processed / training data (downloaded, not committed)
docs/               architecture, API, database and model documentation
```

## Run the backend

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for the interactive API. Without
`TY_DATABASE_URL` the API uses a local SQLite file; with Docker it uses PostGIS:

```bash
cp .env.example .env    # then set TY_JWT_SECRET
docker compose up --build
```

## Train the yield model

```bash
python machine-learning/preprocessing/fetch_faostat.py
python machine-learning/preprocessing/fetch_nasa_power.py
python machine-learning/yield_prediction/train.py
```

The evaluation report lands in `machine-learning/yield_prediction/EVALUATION.md`.

## Tests

```bash
cd backend && python -m pytest
```

## Data sources
* NASA POWER, https://power.larc.nasa.gov (daily and monthly agro-climatology)
* FAOSTAT QCL, https://www.fao.org/faostat (crop yields; FAO-imputed values excluded)
* GASTAT agricultural statistics, https://www.stats.gov.sa (regional crop area and production, 2017-2025)
* Sentinel-2 L2A, Copernicus, served as Cloud-Optimised GeoTIFFs by Earth Search on AWS Open Data
* Allen et al. (1998), FAO Irrigation and Drainage Paper 56
* Ayers & Westcot (1985), FAO Irrigation and Drainage Paper 29 Rev.1 (Maas & Hoffman salinity data)

## Run the frontend

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173 (expects the API on :8000)
```
