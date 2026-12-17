"""Feature construction for direct multi-horizon forecasting.

Design choice (documented in the report): *direct* horizon models
ŷ_{t+h} = f(X_t) rather than recursive one-step models. Direct models avoid
error accumulation across steps and let each horizon have its own dynamics —
standard practice for policy-relevant macro horizons (1–12 months).

Publication-lag convention: a row indexed by t is a forecast made at the END
of month t, predicting CPI inflation for month t+h. CPI for month m is
published mid-month m+1, so the latest available print at origin t is month
t-1: lag1 = y(t-1) is the most recent observed value. No feature may use
y(t) or later — that would be look-ahead through the release calendar.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TARGET = "cpi_yoy"

# Lag set chosen on the validation window (see run_all): the shortlist was
# compared by validation MASE and the winner is used for all reporting.
LAG_SETS = {
    "ar_short": [1, 2, 3, 12],
    "ar_long": [1, 2, 3, 6, 12],
}
X_DRIVERS = ["ppi_yoy", "brent_yoy", "t10yie", "unrate_gap"]


def make_supervised(df: pd.DataFrame, horizon: int, lags: list[int],
                    drivers: list[str] | None = None,
                    target: str = TARGET) -> pd.DataFrame:
    """Return rows where y_{t+horizon} is predicted from information at t."""
    out = pd.DataFrame(index=df.index)
    out["y"] = df[target].shift(-horizon)
    for lag in lags:
        out[f"{target}_lag{lag}"] = df[target].shift(lag)
    for d in drivers or []:
        out[f"{d}_lag0"] = df[d]
    out = out.dropna()
    return out


def split_windows(idx: pd.DatetimeIndex, train_end: str, val_end: str):
    """Time-ordered split; never shuffle time series."""
    train = idx[idx <= pd.Timestamp(train_end)]
    val = idx[(idx > pd.Timestamp(train_end)) & (idx <= pd.Timestamp(val_end))]
    test = idx[idx > pd.Timestamp(val_end)]
    return train, val, test
