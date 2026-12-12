# Built-up vs bare desert model: evaluation

Model `built-hgb-20261212` (scikit-learn HistGradientBoostingClassifier, probability
threshold 0.70 chosen on cross-validation). Full numbers: `EVALUATION.json`.

## What it does
Land analysis keeps the index rules for water (NDWI > 0.20) and vegetation
(NDVI ≥ 0.20). For every other pixel the model decides built-up or bare
soil/desert from six Sentinel-2 bands (B02, B03, B04, B08, B11, B12), NDVI,
NDWI, NDBI, B12/B11, brightness and local texture. Texture matters: towns are a
patchwork of roofs, roads and shade, while open desert is smooth even where it
is as bright as concrete.

## Data
* Labels: ESA WorldCover 2021 v200, class 50 (built-up) against class 60 (bare /
  sparse vegetation). Read straight from the AWS open-data bucket.
* Training: 60 windows of 3 km × 3 km in Sentinel-2 L2A scenes
  S2B_38RLQ_20261014 and S2B_38RLP_20261014 (Buraydah, Unaizah and the desert
  and farms around them); a third of the windows are centred on towns, the rest
  are random. 359,002 sampled pixels (up to 4,000 per class per window).
* External test: 70 other windows from S2B_38RLQ_20260616, S2B_38RLP_20260616
  (another season) and S2B_38RMP_20261014 (a tile not used in training, around
  Al-Mithnab).

## Results
Agreement with WorldCover built-up, over all valid (cloud-free) pixels of the
held-out windows. "False built-up in open land" is the share of pixels called
built-up in windows where WorldCover has under 1% built-up.

| Test set | Method | Precision | Recall | F1 | False built-up in open land |
|---|---|---|---|---|---|
| Grouped 5-fold CV (60 windows) | old NDBI rule | 0.094 | 0.427 | 0.154 | 92.7% |
| | model | 0.766 | 0.749 | 0.758 | 0.6% |
| External test (70 windows) | old NDBI rule | 0.081 | 0.483 | 0.138 | 95.4% |
| | model | 0.735 | 0.772 | 0.753 | 0.2% |
| ↳ 38RLP, June | model | 0.777 | 0.785 | 0.781 | 0.2% |
| ↳ 38RLQ, June | model | 0.661 | 0.771 | 0.712 | 0.3% |
| ↳ 38RMP, Oct (unseen tile) | model | 0.770 | 0.746 | 0.758 | 0.2% |

Spot check, 10 km window south of Buraydah, scene S2B_38RLQ_20261024 (not used
in training): built-up 66.8% with the old rule, 15.2% with the model,
11.2% in WorldCover. Buraydah centre: 42.1% old, 50.0% model, 47.5% WorldCover.

## Limits
* WorldCover is itself a classifier (about 75-80% overall accuracy worldwide)
  and dates from 2021, so towns that grew since then count against the model.
  These are agreement figures, not accuracy against field truth.
* The model only separates built-up from bare ground. Irrigated crops vs natural
  vegetation and fallow fields vs desert still need labelled samples.
* Trained on Al-Qassim only. Other regions should be checked before relying on it.

## Reproduce
```bash
pip install -r backend/requirements.txt
cd machine-learning/land_classification
python extract_samples.py --scene S2B_38RLQ_20261014 --scene S2B_38RLP_20261014 --windows 30 --out samples_oct.npz
python extract_samples.py --scene S2B_38RLQ_20260616 --scene S2B_38RLP_20260616 --scene S2B_38RMP_20261014 \
    --windows 24 --seed 99 --out samples_test.npz
python train.py --train samples_oct.npz --test samples_test.npz
```
Needs network access to `sentinel-cogs.s3.us-west-2.amazonaws.com` and
`esa-worldcover.s3.eu-central-1.amazonaws.com`.
