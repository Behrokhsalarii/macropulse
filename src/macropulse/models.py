"""Forecast models: persistence baseline, direct AR / ARX via OLS.

Every model implements fit(X, y) / predict(X). OLS is solved with
numpy.linalg.lstsq (SVD-based): transparent linear algebra, no black boxes,
stable under moderate collinearity. Prediction intervals come from
split-conformal calibration (evaluation.py), not from OLS normality.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _add_const(X: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(X)), X])


class Persistence:
    """ŷ_{t+h} = y_t. The benchmark any macro model must beat."""
    name = "rw"

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "Persistence":
        self._col = [c for c in X.columns if c.endswith("_lag1")][0]
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return X[self._col].to_numpy()


class DirectOLS:
    """Direct-horizon linear regression on lag/driver features."""
    def __init__(self, name: str = "ols"):
        self.name = name
        self.beta_: np.ndarray | None = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "DirectOLS":
        self.cols_ = list(X.columns)
        A = _add_const(X.to_numpy(dtype=float))
        self.beta_, *_ = np.linalg.lstsq(A, y.to_numpy(dtype=float), rcond=None)
        resid = y.to_numpy(dtype=float) - A @ self.beta_
        self.sigma_ = float(np.std(resid, ddof=A.shape[1]))
        self.cond_ = float(np.linalg.cond(A))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        A = _add_const(X[self.cols_].to_numpy(dtype=float))
        return A @ self.beta_


def build_model(kind: str) -> Persistence | DirectOLS:
    if kind == "rw":
        return Persistence()
    return DirectOLS(name=kind)
