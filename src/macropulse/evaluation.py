"""Evaluation: walk-forward backtest, accuracy metrics, conformal intervals,
Diebold-Mariano tests with Newey-West variance and Holm correction.

Statistical contract:
  * MASE  — scale-free; denominator = in-sample MAE of the one-step naive
            (mean |Δy| on the training window), per Hyndman & Koehler (2006).
  * WMAPE — Σ|e| / Σ|y|; robust when |y| is bounded away from zero (inflation
            YoY levels); MAPE on near-zero inflation is deliberately NOT used.
  * Diebold-Mariano (1995) on squared errors with Newey-West variance;
    lag = h - 1 for overlapping h-step forecasts; Holm-Bonferroni across the
    full family of model × horizon comparisons.
  * Split-conformal intervals (Romano et al., 2019): quantile of |residuals|
    on the validation window; coverage is then *measured* on the test window
    with exact Clopper-Pearson binomial intervals.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .models import build_model


# ------------------------------------------------------------- metrics ----
def mase_scale(y_train: pd.Series) -> float:
    """In-sample MAE of the one-step naive — the MASE denominator."""
    return float(np.mean(np.abs(np.diff(y_train.to_numpy()))))


def accuracy_metrics(y_true: np.ndarray, y_pred: np.ndarray, scale: float) -> dict:
    e = np.asarray(y_true) - np.asarray(y_pred)
    denom = np.sum(np.abs(y_true))
    return {
        "n": int(len(e)),
        "rmse": float(np.sqrt(np.mean(e ** 2))),
        "mae": float(np.mean(np.abs(e))),
        "wmape": float(100 * np.sum(np.abs(e)) / denom) if denom else float("nan"),
        "mase": float(np.mean(np.abs(e)) / scale) if scale > 0 else float("nan"),
    }


# --------------------------------------------------- diebold-mariano ------
def diebold_mariano(e_model: np.ndarray, e_bench: np.ndarray, h: int) -> dict:
    """DM test on squared-error differential with Newey-West (lag h-1)."""
    d = np.asarray(e_bench) ** 2 - np.asarray(e_model) ** 2   # >0: model better
    n = len(d)
    if n < 8:
        return {"stat": float("nan"), "p_value": float("nan"), "mean_d": float(np.mean(d))}
    lag = max(h - 1, 0)
    d0 = d - d.mean()
    gamma0 = d0 @ d0 / n
    nw = gamma0
    for L in range(1, lag + 1):
        w = 1 - L / (lag + 1)                     # Bartlett kernel
        gamma = d0[:-L] @ d0[L:] / n
        nw += 2 * w * gamma
    se = np.sqrt(nw / n)
    stat = float(d.mean() / se) if se > 0 else float("nan")
    p = float(2 * (1 - stats.norm.cdf(abs(stat))))
    return {"stat": stat, "p_value": p, "mean_d": float(d.mean())}


def holm_correction(pvals: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni family-wise error control."""
    items = sorted(pvals.items(), key=lambda kv: (kv[1] if kv[1] == kv[1] else 2.0))
    m = len(items)
    out: dict[str, float] = {}
    running = 0.0
    for rank, (k, p) in enumerate(items):
        adj = min((m - rank) * p, 1.0)
        running = max(running, adj)          # enforce monotonicity
        out[k] = running
    return out


# ------------------------------------------------------- conformal PI -----
def conformal_quantile(resid_val: np.ndarray, alpha: float) -> float:
    """Finite-sample split-conformal quantile of |residual|."""
    r = np.sort(np.abs(np.asarray(resid_val)))
    n = len(r)
    if n == 0:
        raise ValueError("empty calibration residuals")
    q_level = min(np.ceil((n + 1) * (1 - alpha)) / n, 1.0)
    return float(np.quantile(r, q_level, method="higher"))


def clopper_pearson(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    """Exact binomial CI for the empirical coverage k/n."""
    a = 1 - conf
    lo = 0.0 if k == 0 else float(stats.beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi


# --------------------------------------------------- walk-forward core ----
def walk_forward(df: pd.DataFrame, horizon: int, lags: list[int],
                 drivers: list[str] | None, train_end: str, val_end: str) -> dict:
    """Expanding-window walk-forward with monthly refits on the test window.

    Returns point forecasts, conformal intervals and the calibration residuals.
    Model selection inputs (lag set) are decided on the validation window only.
    """
    from .features import make_supervised, split_windows

    sup = make_supervised(df, horizon, lags, drivers)
    train_idx, val_idx, test_idx = split_windows(sup.index, train_end, val_end)
    feature_cols = [c for c in sup.columns if c != "y"]

    kind = "rw" if not drivers and lags == [1] else ("arx" if drivers else "ar")
    # expanding window: predict every test month with all history up to t.
    # TEST residuals are evaluation-only; they are never used for calibration.
    preds: dict[pd.Timestamp, float] = {}
    lo: dict[pd.Timestamp, float] = {}
    hi: dict[pd.Timestamp, float] = {}
    val_resid: list[float] = []

    for t in test_idx:
        model = build_model("rw" if kind == "rw" else "ols")
        train_t = sup.loc[sup.index < t]
        X_tr, y_tr = train_t[feature_cols], train_t["y"]
        model.fit(X_tr, y_tr)
        x_t = sup.loc[[t], feature_cols]
        yhat = float(model.predict(x_t)[0])
        preds[t] = yhat

    # split-conformal calibration: residuals from the validation window ONLY
    val_preds: dict[pd.Timestamp, float] = {}
    for t in val_idx:
        train_t = sup.loc[sup.index < t]
        if len(train_t) < 40:
            continue
        model = build_model("rw" if kind == "rw" else "ols")
        model.fit(train_t[feature_cols], train_t["y"])
        yhat = float(model.predict(sup.loc[[t], feature_cols])[0])
        val_preds[t] = yhat
        val_resid.append(float(sup.loc[t, "y"]) - yhat)

    from . import config
    q = conformal_quantile(np.array(val_resid), config.CONFORMAL_ALPHA)
    for t in preds:
        lo[t], hi[t] = preds[t] - q, preds[t] + q

    return {
        "horizon": horizon,
        "kind": kind,
        "y_true": sup.loc[list(preds), "y"].to_numpy(),
        "y_pred": np.array([preds[t] for t in preds]),
        "pi_lo": np.array([lo[t] for t in preds]),
        "pi_hi": np.array([hi[t] for t in preds]),
        "index": list(preds.keys()),
        "val_true": sup.loc[list(val_preds), "y"].to_numpy(),
        "val_pred": np.array([val_preds[t] for t in val_preds]),
        "q": q,
        "n_val_calib": len(val_resid),
    }
