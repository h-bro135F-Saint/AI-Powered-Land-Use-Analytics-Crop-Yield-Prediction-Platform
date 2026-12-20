"""Train and evaluate the vegetation model for land analysis.

Land analysis called a pixel vegetation when NDVI >= 0.20. On the Asir and
Al-Baha escarpment grass and shrub cover is sparse and often stays under that
value, and in Jazan bright soil between plants pulls NDVI down, so vegetation
was under-counted in the south-west. This script compares NDVI thresholds
(0.20, 0.15, and 0.15 in the south-west only, which land.py now uses) with a
gradient boosted classifier that decides vegetation vs not for every pixel that is not water,
with labels from ESA WorldCover 2021 (classes 10 tree, 20 shrub, 30 grass,
40 cropland, 90 wetland, 95 mangrove = vegetation).

Samples come from extract_samples.py run with --focus veg. Evaluation is always
on pixels the model did not see:
  * leave-one-region-out cross-validation on the training scenes (13 folds);
  * other windows on other dates (the test scenes).
The NDVI rules are scored on the same pixels. WorldCover is itself a model
(about 75-80% overall accuracy, and it dates from 2021), so these are agreement
figures, not field accuracy.

Usage:
    python train_veg.py --train npz/veg_train_*.npz --test npz/veg_test_*.npz
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.land import (  # noqa: E402
    BANDS,
    FEATURE_NAMES,
    SPARSE_NDVI_BY_REGION,
    _box_mean,
    _local_std,
    indices,
    pixel_features,
    reflectance,
    valid_mask,
)

from sites import TILES, landscape_of, region_of  # noqa: E402

SEED = 42
PER_CLASS = 1500  # training pixels per class per window
EVAL_STEP = 3  # score every 3rd row and column (1 pixel in 9) to keep memory small
VEG_CLASSES = (10, 20, 30, 40, 90, 95)
FOCUS = ("Asir", "Al-Baha", "Jazan")


VEG_FEATURE_NAMES = FEATURE_NAMES + ["savi", "msavi", "ndvi_mean5", "ndvi_mean11", "ndvi_std5", "green_red"]


def veg_features(blue, green, red, nir, swir16, swir22) -> np.ndarray:
    """(H, W, F) feature stack for the vegetation model, in VEG_FEATURE_NAMES order.

    The built-up features plus soil-adjusted indices (SAVI, MSAVI), which lift
    sparse plants on bright soil, and NDVI averaged over 50 m and 110 m: shrubs
    and terraces on the escarpment are a scatter of green between rock.
    """
    base = pixel_features(blue, green, red, nir, swir16, swir22)
    ndvi = base[..., FEATURE_NAMES.index("ndvi")]
    with np.errstate(divide="ignore", invalid="ignore"):
        savi = np.nan_to_num(1.5 * (nir - red) / (nir + red + 0.5))
        msavi = np.nan_to_num((2 * nir + 1 - np.sqrt(np.maximum((2 * nir + 1) ** 2 - 8 * (nir - red), 0))) / 2)
        green_red = np.nan_to_num(np.where(red > 0, green / red, 0))
    extra = [savi, msavi, _box_mean(ndvi, 5), _box_mean(ndvi, 11), _local_std(ndvi, 5), green_red]
    return np.concatenate([base, np.stack([np.asarray(f, dtype="float32") for f in extra], axis=-1)], axis=-1)


def load(paths: list[Path], rng) -> list[dict]:
    out = []
    for path in sorted(paths):
        z = np.load(path)
        for w in z["windows"]:
            w = str(w)
            scene = w.rsplit("_", 1)[0]
            dn = {b: z[f"{w}_{b}"].astype("float32") for b in BANDS}
            refl = {b: reflectance(dn[b], "") for b in BANDS}
            idx = indices(refl["red"], refl["nir"], refl["green"], refl["swir16"])
            valid = valid_mask(dn["red"], z[f"{w}_scl"]) & np.isfinite(idx["ndvi"]) & np.isfinite(idx["ndwi"])
            wc = z[f"{w}_worldcover"]
            land = valid & (idx["ndwi"] <= 0.20) & (wc != 0)  # the water rule stays; WorldCover nodata dropped
            X = veg_features(*(refl[b] for b in BANDS))
            ref = np.isin(wc, VEG_CLASSES)
            # training sample: balanced per window
            tr = []
            for label in (1, 0):
                m = np.argwhere(land & (ref == bool(label)))
                if len(m):
                    tr.append(m[rng.choice(len(m), size=min(PER_CLASS, len(m)), replace=False)])
            tr = np.concatenate(tr) if tr else np.zeros((0, 2), int)
            # evaluation grid
            g = np.zeros_like(land)
            g[::EVAL_STEP, ::EVAL_STEP] = True
            ev = land & g
            out.append({
                "id": w, "scene": scene, "region": region_of(scene), "landscape": landscape_of(scene),
                "Xtr": X[tr[:, 0], tr[:, 1]], "ytr": ref[tr[:, 0], tr[:, 1]].astype(int),
                "Xev": X[ev], "yev": ref[ev], "ndvi_ev": idx["ndvi"][ev],
            })
        print("loaded", path.name, len(out), flush=True)
    return out


def make_model() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.08, max_leaf_nodes=31, l2_regularization=1.0,
        class_weight="balanced", random_state=SEED,
    )


def fit(windows: list[dict]) -> HistGradientBoostingClassifier:
    X = np.concatenate([w["Xtr"] for w in windows])
    y = np.concatenate([w["ytr"] for w in windows])
    return make_model().fit(X, y)


def prf(pred: np.ndarray, ref: np.ndarray) -> dict:
    tp = int((pred & ref).sum())
    fp = int((pred & ~ref).sum())
    fn = int((~pred & ref).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {
        "precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
        "pred_share": round(float(pred.mean()), 4) if pred.size else 0.0,
        "ref_share": round(float(ref.mean()), 4) if ref.size else 0.0,
    }


def score_methods(windows: list[dict], preds: dict[str, list[np.ndarray]]) -> dict:
    """{method: {"all": prf, region: prf, landscape: prf}} pooled over pixels."""
    out = {}
    groups = {"all": lambda w: True}
    for r in sorted({w["region"] for w in windows}):
        groups[r] = lambda w, r=r: w["region"] == r
    for ls in sorted({w["landscape"] for w in windows}):
        groups[f"landscape:{ls}"] = lambda w, ls=ls: w["landscape"] == ls
    for name, plist in preds.items():
        out[name] = {}
        for g, sel in groups.items():
            ix = [i for i, w in enumerate(windows) if sel(w)]
            if not ix:
                continue
            pred = np.concatenate([plist[i] for i in ix])
            ref = np.concatenate([windows[i]["yev"] for i in ix])
            out[name][g] = prf(pred, ref)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", nargs="+", type=Path, required=True)
    ap.add_argument("--test", nargs="+", type=Path, required=True)
    ap.add_argument("--save-model", type=Path, help="optional path to save the trained classifier")
    ap.add_argument("--out", type=Path, default=Path(__file__).with_name("EVALUATION_VEG.json"))
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    train = load(args.train, rng)
    test = load(args.test, rng)

    # Leave-one-region-out: probabilities for every training window from a
    # model that never saw its region.
    regions = sorted({w["region"] for w in train})
    cv_prob = [None] * len(train)
    for r in regions:
        model = fit([w for w in train if w["region"] != r])
        for i, w in enumerate(train):
            if w["region"] == r and len(w["Xev"]):
                cv_prob[i] = model.predict_proba(w["Xev"])[:, 1]
            elif w["region"] == r:
                cv_prob[i] = np.zeros(0)
        print("cv fold", r, flush=True)

    # Threshold chosen on the CV predictions only (best pooled F1).
    ref_all = np.concatenate([w["yev"] for w in train])
    prob_all = np.concatenate(cv_prob)
    grid = np.round(np.arange(0.30, 0.86, 0.05), 2)
    f1s = {float(t): prf(prob_all >= t, ref_all)["f1"] for t in grid}
    threshold = max(f1s, key=f1s.get)
    print("threshold", threshold, f1s, flush=True)

    def rules(windows, t):
        return [w["ndvi_ev"] >= t for w in windows]

    def by_region(windows):  # what land.py ships: 0.15 in the south-west, 0.20 elsewhere
        return [w["ndvi_ev"] >= SPARSE_NDVI_BY_REGION.get(w["region"], 0.20) for w in windows]

    cv = score_methods(train, {
        "ndvi_0.20": rules(train, 0.20), "ndvi_0.15": rules(train, 0.15), "by_region": by_region(train),
        "model": [p >= threshold for p in cv_prob],
    })

    final = fit(train)
    test_prob = [final.predict_proba(w["Xev"])[:, 1] if len(w["Xev"]) else np.zeros(0) for w in test]
    te = score_methods(test, {
        "ndvi_0.20": rules(test, 0.20), "ndvi_0.15": rules(test, 0.15), "by_region": by_region(test),
        "model": [p >= threshold for p in test_prob],
    })

    version = "veg-hgb-" + datetime.now(timezone.utc).strftime("%Y%m%d")
    meta = {
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "features": VEG_FEATURE_NAMES,
        "threshold": threshold,
        "threshold_f1_cv": f1s,
        "sklearn_version": sklearn.__version__,
        "label_source": "ESA WorldCover 2021 v200; vegetation = classes 10, 20, 30, 40, 90, 95",
        "train_scenes": sorted({w["scene"] for w in train}),
        "train_windows": len(train),
        "train_pixels": int(sum(len(w["ytr"]) for w in train)),
        "test_scenes": sorted({w["scene"] for w in test}),
        "test_windows": len(test),
    }
    if args.save_model:  # not shipped: it did not beat the region-aware NDVI rule (see EVALUATION_VEG.md)
        joblib.dump(final, args.save_model, compress=3)
    report = {**meta, "cv_leave_one_region_out": cv, "test": te}
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    def line(res, g):
        return " | ".join(f"{m}: F1 {res[m][g]['f1']:.3f} share {res[m][g]['pred_share']:.3f}" for m in res if g in res[m])

    for name, res in (("CV", cv), ("TEST", te)):
        print(f"== {name}")
        for g in ["all", *FOCUS, *[k for k in res["model"] if k not in ("all", *FOCUS)]]:
            if g in res["model"]:
                print(f"{g:28s} WC {res['model'][g]['ref_share']:.3f} | {line(res, g)}")


if __name__ == "__main__":
    main()
