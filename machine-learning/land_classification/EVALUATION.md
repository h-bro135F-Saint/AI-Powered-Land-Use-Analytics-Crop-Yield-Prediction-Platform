# Land classification across Saudi Arabia: evaluation

Model `built-hgb-20261220` (scikit-learn HistGradientBoostingClassifier, probability
threshold 0.75 chosen on leave-one-region-out cross-validation). Full numbers:
`EVALUATION.json`. Previous model: `built-hgb-20261212`, trained on Al-Qassim only.

## What it does
Land analysis keeps the index rules for water (NDWI > 0.20) and vegetation
(NDVI ≥ 0.20). For every other pixel the model decides built-up or bare
soil/desert from six Sentinel-2 bands (B02, B03, B04, B08, B11, B12), NDVI,
NDWI, NDBI, B12/B11, brightness and local texture.

## Reflectance fix
Earth Search's Sentinel-2 COGs already have the baseline 04.00 offset (-1000)
removed; the item says so in `earthsearch:boa_offset_applied`. The service
subtracted it again, so every band was 0.1 too low. Over open sea that gives
negative reflectance and an NDWI below zero, so **the sea was not detected as
water on any coast**; in the mountains and on dark lava fields shade and dark
rock read as vegetation. The fix (`reflectance(..., offset_applied=True)`) and
the retrained model go together.

## Data
* Labels: ESA WorldCover 2021 v200, read from the AWS open-data bucket.
* 19 Sentinel-2 tiles over all 13 regions (`sites.py`): towns and farms in each
  region, plus coast (Dammam/Qatif, Jeddah, Jazan), escarpment mountains
  (Taif, Abha, Al-Baha) and sand seas (An Nafud, Rub al Khali edge).
* Training: 210 windows of 3 km × 3 km in 18 scenes from October-November 2026,
  a third centred on towns. 430,926 sampled pixels.
* Test: 150 other windows from 17 scenes on other dates (October-December 2026).

## Built-up agreement with WorldCover
"False built-up in open land" is the share of pixels called built-up in windows
where WorldCover has under 1% built-up. "Live before" is the site as it ran
before this change (double offset, Al-Qassim model).

| Test set | Method | Precision | Recall | F1 | False built-up in open land |
|---|---|---|---|---|---|
| Leave-one-region-out CV (210 windows) | NDBI rule | 0.070 | 0.377 | 0.117 | 76.2% |
| | new model | 0.688 | 0.791 | 0.736 | 1.2% |
| Other dates, all regions (150 windows) | NDBI rule | 0.086 | 0.391 | 0.141 | 66.4% |
| | live before | 0.615 | 0.680 | 0.645 | 1.8% |
| | new model | 0.702 | 0.742 | 0.722 | 0.8% |

F1 / false built-up in open land on the other-date test windows, per region:

| Region | Zone | Live before | New |
|---|---|---|---|
| Riyadh | centre | 0.643 / 0.5% | 0.659 / 0.8% |
| Qassim | centre | 0.686 / 0.4% | 0.723 / 0.4% |
| Eastern Province | east | 0.728 / 0.7% | 0.783 / 0.7% |
| Makkah | west | 0.614 / 4.7% | 0.696 / 2.5% |
| Madinah | west | 0.591 / 11.6% | 0.746 / 1.8% |
| Tabuk | north | 0.613 / 5.3% | 0.743 / 2.2% |
| Hail | north | 0.730 / 0.3% | 0.820 / 0.1% |
| Al-Jouf | north | 0.637 / 0.0% | 0.664 / 0.3% |
| Northern Borders | north | 0.723 / 0.1% | 0.716 / 0.1% |
| Asir | south | 0.578 / 5.3% | 0.719 / 1.1% |
| Jazan | south | 0.561 / 0.5% | 0.617 / 0.0% |
| Najran | south | 0.684 / 0.2% | 0.769 / 0.1% |
| Al-Baha | south | 0.462 / 2.2% | 0.593 / 1.3% |

## Water and vegetation thresholds
Agreement of the fixed thresholds with WorldCover on the test windows.

| Check | Live before | After the reflectance fix |
|---|---|---|
| Sea found as water, coast tiles (WorldCover water 40%) | 2.4% | 91.5% (precision 0.999) |
| ↳ Eastern Province / Jazan / Makkah | 3.3% / 0% / 1.2% | 88.4% / 99.9% / 95.8% |
| False water in mountains (WorldCover ≈ 0%) | 3.2% of pixels | 0.0% |
| Vegetation share, Al-Baha (WorldCover 43.0%) | 77.8% | 37.6% |
| Vegetation share, Asir (WorldCover 16.2%) | 42.9% | 8.0% |
| Vegetation share, Madinah (WorldCover 2.4%) | 29.0% | 3.6% |

NDWI > 0.20 needs no change. NDVI ≥ 0.20 stays: across all test windows it is
the best single value inland and on sand (F1 0.61 and 0.70). In the mountains
0.15 would score a little better (F1 0.68 vs 0.61) because grass and shrubland
on the Asir and Al-Baha escarpment is sparse; in Jazan most of the vegetation
WorldCover misses is rain-fed cropland that was fallow on the scene date
(median NDVI 0.10), which no threshold can fix.

## Limits
* WorldCover is itself a classifier (about 75-80% overall accuracy worldwide)
  and dates from 2021. These are agreement figures, not field accuracy.
* The model only separates built-up from bare ground. Irrigated crops vs natural
  vegetation and fallow fields vs desert still need labelled samples.
* Built-up is hardest in the mountains (F1 0.59-0.72), where villages are small
  and mixed with terraces and rock.

## Reproduce
```bash
pip install -r backend/requirements.txt
cd machine-learning/land_classification
# one file per scene; scene lists are in EVALUATION.json (train_scenes, test_scenes)
for s in $TRAIN_SCENES; do python extract_samples.py --scene $s --windows 12 --seed 11 --out npz/train_$s.npz; done
for s in $TEST_SCENES;  do python extract_samples.py --scene $s --windows 9  --seed 99 --out npz/test_$s.npz;  done
python train.py --train npz/train_*.npz --test npz/test_*.npz --baseline previous_model.joblib
```
Needs network access to `sentinel-cogs.s3.us-west-2.amazonaws.com` and
`esa-worldcover.s3.eu-central-1.amazonaws.com`. Scenes were listed with S3
ListObjects on the sentinel-cogs bucket.
