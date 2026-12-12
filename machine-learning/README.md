# Machine learning

| Model | Status | Code |
|---|---|---|
| Crop yield | Training pipeline ready; needs data download | `yield_prediction/train.py` |
| Water requirement | Implemented, tested against FAO-56 examples | `backend/app/services/water.py` |
| Crop recommendation | Rule-based (no labelled Saudi data yet) | `crop_recommendation/README.md` |
| Land classification | Index rules for water/vegetation + trained built-up vs desert model (WorldCover labels) | `land_classification/README.md` |

## Train the yield model

```bash
pip install -r backend/requirements.txt
python machine-learning/preprocessing/fetch_faostat.py      # FAOSTAT yields
python machine-learning/preprocessing/fetch_nasa_power.py   # NASA POWER monthly climate
python machine-learning/yield_prediction/train.py
```

Outputs `saved_models/yield_model.joblib`, `saved_models/yield_model.json` and
`yield_prediction/EVALUATION.md`. Network access is needed to
`bulks-faostat.fao.org` and `power.larc.nasa.gov`.
