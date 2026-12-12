"""The yield model object that train.py pickles and the API loads.

It predicts the change from last season's yield, r = log(y / y_lag1), as the
mean of a few regularised regressors fitted on the yield-path features in
`yield_features.TREND_FEATURES`, then returns y_lag1 * exp(r). Predicting the
change (not the level) means a model that has learnt nothing falls back to
"same as last year" instead of something worse.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.ml.yield_features import TREND_FEATURES

TARGET_CLIP = 0.5  # |log change| above this (≈ ±65%) is clipped when fitting, so a few data breaks do not dominate


class YieldChangeEnsemble:
    def __init__(self, members: dict, features: list[str] | None = None):
        self.members = members  # name -> unfitted sklearn estimator
        self.features = list(features or TREND_FEATURES)

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> "YieldChangeEnsemble":
        r = np.clip(np.log(np.asarray(y) / X["yield_lag1"].to_numpy()), -TARGET_CLIP, TARGET_CLIP)
        for m in self.members.values():
            m.fit(X[self.features].to_numpy(), r)
        return self

    def predict_change(self, X: pd.DataFrame) -> np.ndarray:
        F = X[self.features].to_numpy()
        return np.mean([m.predict(F) for m in self.members.values()], axis=0)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return X["yield_lag1"].to_numpy() * np.exp(self.predict_change(X))
