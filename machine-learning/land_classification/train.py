"""Train and evaluate the built-up vs bare-desert model for land analysis.

The rule-based land classes call a pixel built-up when NDBI > 0.10, and bright
desert soil in Al-Qassim passes that test. This script trains a gradient
boosted classifier that decides, among pixels that are neither water nor
vegetation, whether a pixel is built-up or bare ground. Labels come from ESA
WorldCover 2021 (class 50 built-up, class 60 bare / sparse vegetation), read by
extract_samples.py.

Evaluation, always on windows the model did not see:
  * grouped 5-fold cross-validation by window on the training scenes;
  * an external test file: other windows, another season and another tile.
The old NDBI rule is scored on the same pixels. WorldCover is itself a model
(about 75-80% overall accuracy globally) and dates from 2021, so "agreement
with WorldCover" is the measure here, not ground truth.

Usage:
    python train.py --train samples_oct.npz --test samples_test.npz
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
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.land import (  # noqa: E402
    BANDS,
    BUILT_MODEL_FILE,
    FEATURE_NAMES,
    classify,
    indices,
    pixel_features,
    reflectance,
    valid_mask,
)

SEED = 42
PER_CLASS = 4000  # training pixels per class per window
OUT = ROOT / "machine-learning" / "saved_models"


def load(path: Path, date_of) -> list[dict]:
    z = np.load(path)
    out = []
    for i, w in enumerate(z["windows"]):
        w = str(w)
        scene = w.rsplit("_", 1)[0]
        dn = {b: z[f"{w}_{b}"].astype("float32") for b in BANDS}
        refl = {b: reflectance(dn[b], date_of(scene)) for b in BANDS}
        valid = valid_mask(dn["red"], z[f"{w}_scl"])
        idx = indices(refl["red"], refl["nir"], refl["green"], refl["swir16"])
        old = classify(idx["ndvi"], idx["ndwi"], idx["ndbi"], valid)
        candidate = valid & (old != 255) & (np.isin(old, (3, 4)))  # neither water nor vegetation
        out.append({
            "i": i, "id": w, "scene": scene, "wc": z[f"{w}_worldcover"], "valid": valid & (old != 255),
            "old": old, "candidate": candidate, "X": pixel_features(*(refl[b] for b in BANDS)),
        })
    return out


def scene_date(scene: str) -> str:
    d = scene.split("_")[2]
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}"


def sample(windows: list[dict], rng) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    Xs, ys, gs = [], [], []
    for w in windows:
        gi = w["i"]
        for label, wc_class in ((1, 50), (0, 60)):
            m = np.argwhere(w["candidate"] & (w["wc"] == wc_class))
            if len(m) == 0:
                continue
            pick = m[rng.choice(len(m), size=min(PER_CLASS, len(m)), replace=False)]
            Xs.append(w["X"][pick[:, 0], pick[:, 1]])
            ys.append(np.full(len(pick), label))
            gs.append(np.full(len(pick), gi))
    return np.concatenate(Xs), np.concatenate(ys), np.concatenate(gs)


def make_model() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.08, max_leaf_nodes=31, l2_regularization=1.0,
        class_weight="balanced", random_state=SEED,
    )


def predict_built(model, w: dict, threshold: float) -> np.ndarray:
    """Built-up mask over the whole window: model on candidate pixels only."""
    built = np.zeros(w["wc"].shape, dtype=bool)
    m = w["candidate"]
    if m.any():
        built[m] = model.predict_proba(w["X"][m])[:, 1] >= threshold
    return built


def score(windows: list[dict], built_of) -> dict:
    """Built-up agreement with WorldCover over all valid pixels."""
    tp = fp = fn = 0
    desert_share, desert_px = 0.0, 0
    per_window = []
    for w in windows:
        v = w["valid"]
        pred = built_of(w) & v
        ref = (w["wc"] == 50) & v
        tp += int((pred & ref).sum())
        fp += int((pred & ~ref).sum())
        fn += int((~pred & ref).sum())
        n = int(v.sum())
        ref_share = ref.sum() / n if n else 0
        pred_share = pred.sum() / n if n else 0
        per_window.append({"window": w["id"], "worldcover_built": round(float(ref_share), 4), "predicted_built": round(float(pred_share), 4)})
        if ref_share < 0.01:  # open land with (almost) no town in WorldCover
            desert_share += pred.sum()
            desert_px += n
    p = tp / (tp + fp) if tp + fp else 0
    r = tp / (tp + fn) if tp + fn else 0
    return {
        "precision": round(p, 3), "recall": round(r, 3),
        "f1": round(2 * p * r / (p + r), 3) if p + r else 0, "iou": round(tp / (tp + fp + fn), 3) if tp + fp + fn else 0,
        "false_built_share_in_open_land": round(desert_share / desert_px, 4) if desert_px else None,
        "open_land_windows": sum(1 for x in per_window if x["worldcover_built"] < 0.01),
        "windows": len(per_window), "per_window": per_window,
    }


def old_rule(w: dict) -> np.ndarray:
    return w["old"] == 3


def summary(name: str, s: dict) -> None:
    print(f"  {name:<26} precision {s['precision']:.3f}  recall {s['recall']:.3f}  F1 {s['f1']:.3f}  IoU {s['iou']:.3f}  "
          f"false built-up in open land {100 * (s['false_built_share_in_open_land'] or 0):.1f}%")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", type=Path, required=True)
    ap.add_argument("--test", type=Path, required=True)
    ap.add_argument("--report", type=Path, default=Path(__file__).with_name("EVALUATION.json"))
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)

    train_w = load(args.train, scene_date)
    test_w = load(args.test, scene_date)
    print(f"train windows {len(train_w)}, test windows {len(test_w)}")

    # Grouped CV by window: choose the probability threshold on out-of-fold windows.
    X, y, g = sample(train_w, rng)
    oof_models = {}
    for k, (tr, te) in enumerate(GroupKFold(n_splits=5).split(X, y, g)):
        mdl = make_model().fit(X[tr], y[tr])
        for gi in np.unique(g[te]):
            oof_models[int(gi)] = mdl
    thresholds = np.round(np.arange(0.3, 0.91, 0.05), 2)
    cv = {}
    for t in thresholds:
        cv[float(t)] = score(train_w, lambda w, t=t: predict_built(oof_models[w["i"]], w, t)
                             if w["i"] in oof_models else np.zeros_like(w["valid"]))
    best_t = max(cv, key=lambda t: cv[t]["f1"])
    cv_old = score(train_w, old_rule)
    print("Grouped 5-fold CV on training windows (held-out windows only):")
    summary("old NDBI rule", cv_old)
    summary(f"model, threshold {best_t}", cv[best_t])

    model = make_model().fit(X, y)
    test_old = score(test_w, old_rule)
    test_new = score(test_w, lambda w: predict_built(model, w, best_t))
    print("External test (other windows, June scenes and tile 38RMP):")
    summary("old NDBI rule", test_old)
    summary("model", test_new)
    by_scene = {}
    for sc in sorted({w["scene"] for w in test_w}):
        ws = [w for w in test_w if w["scene"] == sc]
        by_scene[sc] = {"old": score(ws, old_rule), "model": score(ws, lambda w: predict_built(model, w, best_t))}
        print(f" {sc}")
        summary("old NDBI rule", by_scene[sc]["old"])
        summary("model", by_scene[sc]["model"])
        for d in (by_scene[sc]["old"], by_scene[sc]["model"]):
            d.pop("per_window")

    version = "built-hgb-" + datetime.now(timezone.utc).strftime("%Y%m%d")
    meta = {
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "features": FEATURE_NAMES,
        "threshold": best_t,
        "sklearn_version": sklearn.__version__,
        "label_source": "ESA WorldCover 2021 v200 (50 built-up vs 60 bare / sparse vegetation)",
        "train_scenes": sorted({w["scene"] for w in train_w}),
        "train_windows": len(train_w),
        "train_pixels": int(len(y)),
        "test_scenes": sorted({w["scene"] for w in test_w}),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, OUT / BUILT_MODEL_FILE, compress=3)
    (OUT / BUILT_MODEL_FILE.replace(".joblib", ".json")).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for d in (cv_old, cv[best_t], test_old, test_new):
        d.pop("per_window", None)
    report = {
        **meta,
        "cv": {"old_rule": cv_old, "model": cv[best_t],
               "threshold_f1": {str(t): cv[t]["f1"] for t in thresholds}},
        "test": {"old_rule": test_old, "model": test_new, "by_scene": by_scene},
    }
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("saved", OUT / BUILT_MODEL_FILE)


if __name__ == "__main__":
    main()
