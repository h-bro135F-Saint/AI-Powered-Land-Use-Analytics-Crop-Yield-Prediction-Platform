# Vegetation in the south-west: evaluation

Land analysis counted a pixel as vegetation when NDVI ≥ 0.20. Grass and shrubs on the
Sarawat escarpment (Asir, Al-Baha, the Taif highlands of Makkah) and on the Jazan plain are
sparse, so much of that cover stays under 0.20 and was reported as bare ground.
**Change:** vegetation now starts at NDVI ≥ 0.15 in Asir, Al-Baha, Jazan and Makkah, and stays at
0.20 elsewhere (`SPARSE_NDVI_BY_REGION` in `backend/app/services/land.py`). The API reports the value
used as `vegetation_ndvi_min`. Full numbers: `EVALUATION_VEG.json`.

## Data
* Labels: ESA WorldCover 2021 v200; vegetation = tree, shrub, grass, cropland, wetland, mangrove.
  Water pixels (NDWI > 0.20, unchanged) are left out.
* The same 18 training scenes and 17 test scenes (other dates) as the built-up model, with a third of
  the windows centred on vegetation (`extract_samples.py --focus veg`): 264 training windows and
  164 test windows of 3 km × 3 km, scored on 1 pixel in 9.

## Results
F1 for vegetation against WorldCover, and the share of land called vegetation (WorldCover share in brackets).

| Region | WorldCover | NDVI ≥ 0.20 (before) | NDVI ≥ 0.15 here (now) | Trained classifier |
|---|---|---|---|---|
| **Other dates (test)** | | | | |
| Asir | 45.4% | 0.913 / 40.9% | **0.930 / 46.4%** | 0.922 / 44.9% |
| Al-Baha | 36.9% | 0.726 / 26.9% | **0.754 / 39.5%** | 0.721 / 37.7% |
| Jazan | 32.5% | 0.600 / 23.3% | **0.632 / 29.2%** | 0.639 / 39.5% |
| Makkah | 29.8% | 0.558 / 16.7% | **0.702 / 28.9%** | 0.716 / 29.7% |
| All 13 regions | 15.2% | 0.685 / 11.8% | **0.727 / 14.7%** | 0.700 / 19.6% |
| **Leave-one-region-out (training scenes)** | | | | |
| Asir | 35.7% | 0.709 / 21.2% | **0.803 / 30.0%** | 0.718 / 24.6% |
| Al-Baha | 27.3% | 0.641 / 27.8% | **0.683 / 39.8%** | 0.681 / 42.1% |
| Jazan | 64.4% | 0.727 / 44.6% | **0.763 / 55.5%** | 0.792 / 74.5% |
| Makkah | 25.2% | 0.357 / 9.4% | **0.541 / 17.7%** | 0.672 / 21.4% |
| All 13 regions | 16.1% | 0.632 / 11.3% | **0.681 / 14.0%** | 0.693 / 18.5% |

"Now" is NDVI ≥ 0.15 in the four south-western regions and ≥ 0.20 in the other nine.

## Why a threshold and not the trained classifier
`train_veg.py` also trains a gradient boosted classifier (the built-up features plus SAVI, MSAVI and NDVI
averaged over 50 m and 110 m). In the south-west it is about as good as NDVI ≥ 0.15, but it calls far
too much vegetation in the centre and north (Riyadh F1 0.46 vs 0.68 on the test dates, Qassim share 44%
vs WorldCover 21%), because WorldCover's 2021 cropland includes pivots that are fallow on a given date.
The simpler rule is better overall on the test dates (F1 0.727 vs 0.700) and easy to explain, so it ships
and the classifier is not saved.

Lowering the threshold everywhere does not help: it lowers F1 in Riyadh, Qassim, Madinah, the Eastern
Province and the Northern Borders on the test dates, where 0.15 picks up dark soil and shade.

## Honest limits
* The four regions were picked because 0.15 beat 0.20 there in cross-validation; the test dates agree
  for all four, but they were looked at before the change was made, so read them as confirmation, not
  an untouched test.
* In Jazan much of what WorldCover maps is rain-fed cropland that is bare outside the rainy season.
  No single-date threshold finds it; F1 there stays near 0.63. A season-long NDVI maximum (several
  scenes per analysis) would, at the cost of slower analyses.
* WorldCover is itself a model (about 75-80% accurate worldwide) from 2021, so these are agreement
  figures, not field accuracy.

## Reproduce
```bash
# scene lists: EVALUATION_VEG.json (train_scenes, test_scenes)
for s in $TRAIN_SCENES; do python extract_samples.py --scene $s --windows 15 --seed 21 --focus veg --out npz/veg_train_$s.npz; done
for s in $TEST_SCENES;  do python extract_samples.py --scene $s --windows 10 --seed 98 --focus veg --out npz/veg_test_$s.npz;  done
python train_veg.py --train npz/veg_train_*.npz --test npz/veg_test_*.npz
```
