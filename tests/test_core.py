"""Unit tests — fast, offline, deterministic. Run: pytest -q"""
import numpy as np
import pandas as pd
import pytest

from macropulse import config
from macropulse.evaluation import (accuracy_metrics, clopper_pearson,
                                   conformal_quantile, diebold_mariano,
                                   holm_correction, mase_scale)
from macropulse.features import make_supervised, split_windows
from macropulse.models import DirectOLS, Persistence


# ---------------------------------------------------------------- data ----
def synthetic_macro(n=240, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2000-01-01", periods=n, freq="MS")
    y = np.zeros(n)
    for t in range(1, n):
        y[t] = 0.7 * y[t - 1] + rng.normal(0, 1)
    return pd.DataFrame({"cpi_yoy": y, "ppi_yoy": y * 0.5 + rng.normal(0, 1, n),
                         "brent_yoy": rng.normal(0, 10, n),
                         "t10yie": np.full(n, 2.0), "unrate_gap": rng.normal(0, 0.5, n)},
                        index=idx)


# ------------------------------------------------------------- features ---
def test_make_supervised_shapes():
    df = synthetic_macro()
    sup = make_supervised(df, horizon=3, lags=[1, 2, 12])
    assert len(sup) == len(df) - 12 - 3 + 1 - 1 or len(sup) > 200
    assert "y" in sup and "cpi_yoy_lag12" in sup.columns
    # y at t equals cpi_yoy at t+3
    i = sup.index[5]
    assert sup.loc[i, "y"] == pytest.approx(df.loc[i + pd.offsets.MonthBegin(3), "cpi_yoy"])


def test_split_windows_ordered():
    idx = pd.date_range("2000-01-01", periods=120, freq="MS")
    tr, va, te = split_windows(idx, "2005-12-01", "2007-12-01")
    assert tr.max() < va.min() < te.min()


# --------------------------------------------------------------- models ---
def test_ols_recovers_ar_process():
    """Publication-lag convention: row t forecasts y_{t+1} from y_{t-1}
    (the latest print available at origin t). Under a true AR(1) with
    phi = 0.7, the direct regression coefficient is phi^2 = 0.49."""
    df = synthetic_macro(n=520, seed=7).iloc[60:]  # burn-in for stationarity
    sup = make_supervised(df, horizon=1, lags=[1])
    m = DirectOLS().fit(sup[["cpi_yoy_lag1"]], sup["y"])
    assert m.beta_[1] == pytest.approx(0.49, abs=0.08)


def test_publication_lag_convention():
    """Features at origin t must use y at t-1 (CPI for month m is published
    in m+1) — the design must never peek at the not-yet-released y_t."""
    df = synthetic_macro()
    sup = make_supervised(df, horizon=1, lags=[1, 2])
    i = sup.index[30]
    assert sup.loc[i, "cpi_yoy_lag1"] == df.loc[i - pd.offsets.MonthBegin(1), "cpi_yoy"]
    assert sup.loc[i, "y"] == df.loc[i + pd.offsets.MonthBegin(1), "cpi_yoy"]


def test_persistence_predicts_last_value():
    df = synthetic_macro()
    sup = make_supervised(df, horizon=1, lags=[1])
    p = Persistence().fit(sup[["cpi_yoy_lag1"]], sup["y"])
    pred = p.predict(sup[["cpi_yoy_lag1"]])
    assert pred[0] == sup["cpi_yoy_lag1"].iloc[0]


# ------------------------------------------------------------- metrics ----
def test_mase_scale_positive():
    s = pd.Series(np.linspace(0, 5, 50))
    assert mase_scale(s) > 0


def test_accuracy_metrics_perfect():
    y = np.array([1.0, 2.0, 3.0])
    m = accuracy_metrics(y, y.copy(), scale=1.0)
    assert m["rmse"] == 0 and m["mase"] == 0 and m["wmape"] == 0


def test_conformal_quantile_covers():
    resid = np.random.default_rng(1).normal(0, 1, 500)
    q = conformal_quantile(resid, alpha=0.10)
    # fresh residuals should fall inside ±q about 90% of the time
    fresh = np.random.default_rng(2).normal(0, 1, 5000)
    cov = np.mean(np.abs(fresh) <= q)
    assert 0.87 <= cov <= 0.93


def test_clopper_pearson_bounds():
    lo, hi = clopper_pearson(90, 100)
    assert 0 < lo < 0.9 < hi < 1


def test_dm_detects_superior_model():
    rng = np.random.default_rng(3)
    e_bad = rng.normal(0, 2.0, 300)
    e_good = rng.normal(0, 1.0, 300)
    d = diebold_mariano(e_good, e_bad, h=1)
    assert d["p_value"] < 0.01 and d["mean_d"] > 0


def test_holm_monotone():
    adj = holm_correction({"a": 0.01, "b": 0.02, "c": 0.5})
    assert adj["a"] <= adj["b"] <= adj["c"]


# --------------------------------------------------- rq2 within algebra ---
def test_fe_recovers_interaction():
    from macropulse.analysis_rq2 import fit_fe
    rng = np.random.default_rng(11)
    rows = []
    for c in range(12):
        exposure = rng.uniform(0, 30)
        for t in range(25):
            shock = rng.normal(0, 5)
            rows.append({"country_code": f"C{c}", "year": t, "exposure": exposure,
                         "brent_yoy": shock, "gdp_growth": rng.normal(2, 1),
                         "d_infl": 0.05 * shock * exposure / 100 + rng.normal(0, 0.3)})
    df = pd.DataFrame(rows)
    df["oil_x_exposure"] = df["brent_yoy"] * df["exposure"] / 100.0
    fit = fit_fe(df, ["oil_x_exposure", "gdp_growth"])
    assert fit["beta"][0] == pytest.approx(0.05, abs=0.02)
