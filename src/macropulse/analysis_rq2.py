"""RQ2 — oil pass-through to inflation across countries.

Design (the econometrics matter as much as the coefficients):

    Δπ_it = α_i + λ_t + β · (brent_yoy_t × exposure_i) + γ'X_it + ε_it

* Δπ_it  : change in CPI inflation (pp) vs previous year
* α_i    : country fixed effects (time-invariant country traits)
* λ_t    : year fixed effects — these ABSORB the common oil shock itself;
  β is therefore identified only from *differential exposure* across
  countries. That is deliberate: with 20 countries hit by the same world
  oil price, cross-country variation in exposure is the only credible
  variation left. This is stated in the report as an identification choice.
* exposure_i : mean oil rents (% of GDP) over the sample — a pre-determined
  structural measure, not a fitted outcome.
* SEs    : cluster-robust by country (20 clusters → small-cluster caveat is
  reported), plus a country-level nonparametric bootstrap CI as robustness.

All code is explicit OLS algebra — auditable line by line.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .utils import get_logger, seed_everything

log = get_logger("macropulse.rq2")


def prepare_panel(wb: pd.DataFrame, min_oil_years: int = 8) -> pd.DataFrame:
    df = wb.sort_values(["country_code", "year"]).copy()
    df["d_infl"] = df.groupby("country_code")["inflation_cpi"].diff()
    df["exposure"] = df.groupby("country_code")["oil_rents_gdp"].transform(
        lambda s: s.expanding(min_periods=min_oil_years).mean())
    df["d_gdp"] = df.groupby("country_code")["gdp_growth"].diff()
    # complete-case on the variables used in the regression
    cols = ["d_infl", "brent_yoy", "exposure", "gdp_growth", "country_code", "year"]
    df = df.dropna(subset=cols).reset_index(drop=True)
    # Winsorize Δinflation at the 1st/99th percentile: a handful of
    # hyperinflation accelerations (e.g. Brazil's Plano-Real era) would
    # otherwise dominate the fit. Raw values remain in data/processed;
    # the bounds are recorded in results.json for transparency.
    lo, hi = df["d_infl"].quantile([0.01, 0.99])
    df["d_infl_raw"] = df["d_infl"]
    df["d_infl"] = df["d_infl"].clip(lo, hi)
    df.attrs["winsor_bounds"] = (float(lo), float(hi))
    return df


def _demean(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Within transformation: remove country and year means (two-way FE)."""
    out = df[cols].copy()
    for c in cols:
        out[c] = out[c] - df.groupby("country_code")[c].transform("mean")
        out[c] = out[c] - df.groupby("year")[c].transform("mean")
        # re-add grand mean removed twice
        out[c] = out[c] + df[c].mean()
    return out


def fit_fe(df: pd.DataFrame, x_cols: list[str]) -> dict:
    """Two-way FE OLS via within transformation + cluster-robust SE."""
    d = _demean(df, ["d_infl"] + x_cols)
    X = d[x_cols].to_numpy()
    y = d["d_infl"].to_numpy()
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    # cluster-robust sandwich (country clusters)
    clusters = df["country_code"].to_numpy()
    uniq = np.unique(clusters)
    G = len(uniq)
    N, K = X.shape
    meat = np.zeros((K, K))
    for g in uniq:
        mask = clusters == g
        Xg, ug = X[mask], resid[mask]
        s = Xg.T @ ug
        meat += np.outer(s, s)
    XtX_inv = np.linalg.pinv(X.T @ X)
    V = XtX_inv @ meat @ XtX_inv * ((G / (G - 1)) * ((N - 1) / max(N - K, 1)))
    se = np.sqrt(np.diag(V))
    tval = beta / se
    # small-cluster t reference (G-1 df)
    from scipy import stats as st
    pval = 2 * (1 - st.t.cdf(np.abs(tval), df=G - 1))
    return {"beta": beta, "se": se, "t": tval, "p": pval, "n": N, "k": K,
            "clusters": G, "r2_within": 1 - resid @ resid / ((y - y.mean()) @ (y - y.mean()))}


def bootstrap_beta(df: pd.DataFrame, x_cols: list[str], B: int = 2000) -> dict:
    """Nonparametric bootstrap over countries (cluster bootstrap)."""
    rng = seed_everything()
    countries = df["country_code"].unique()
    draws = []
    for _ in range(B):
        pick = rng.choice(countries, size=len(countries), replace=True)
        parts = [df[df["country_code"] == c] for c in pick]
        sample = pd.concat(parts, ignore_index=True)
        try:
            draws.append(fit_fe(sample, x_cols)["beta"])
        except np.linalg.LinAlgError:
            continue
    arr = np.array(draws)
    lo, hi = np.percentile(arr, [2.5, 97.5], axis=0)
    return {"boot_mean": arr.mean(axis=0).tolist(),
            "boot_ci_lo": lo.tolist(), "boot_ci_hi": hi.tolist(), "B": len(draws)}


def mean_group_slopes(df: pd.DataFrame) -> pd.DataFrame:
    """Country-by-country pass-through (Pesaran–Smith mean-group logic).

    For each country: Δπ_t = a + b1·brent_yoy_t + b2·brent_yoy_{t-1} + u_t
    with HAC (Newey–West, lag 2) standard errors. The short-run pass-through
    reported is b = b1 + b2 (cumulative effect over ~two years), which is the
    level-interpretation quantity the year-FE interaction cannot deliver
    (year fixed effects absorb the common oil shock). The mean of the
    country-specific slopes is the mean-group estimator; group differences
    are tested across country slopes.
    """
    rows = []
    for code, g in df.groupby("country_code"):
        g = g.sort_values("year").dropna(subset=["d_infl", "brent_yoy"])
        if len(g) < 12:
            continue
        g = g.copy()
        g["brent_l1"] = g["brent_yoy"].shift(1)
        g = g.dropna(subset=["brent_l1"])
        X = np.column_stack([np.ones(len(g)), g["brent_yoy"], g["brent_l1"]])
        y = g["d_infl"].to_numpy()
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        u = y - X @ beta
        n, k = X.shape
        # Newey-West HAC, lag 2
        S = X.T @ (X * u[:, None]) / n
        for L in range(1, 3):
            w = 1 - L / 3
            G = X[L:].T @ (X[:-L] * u[L:, None]) / n
            S = S + w * (G + G.T)
        XtX = X.T @ X / n
        V = np.linalg.pinv(XtX) @ S @ np.linalg.pinv(XtX) / n
        se = np.sqrt(np.diag(V))
        b = beta[1] + beta[2]
        se_b = np.sqrt(V[1, 1] + V[2, 2] + 2 * V[1, 2])
        rows.append({"country_code": code, "n_years": n, "b_short": float(beta[1]),
                     "b_lag": float(beta[2]), "b_cum": float(b),
                     "se_cum": float(se_b), "t_cum": float(b / se_b) if se_b > 0 else np.nan})
    out = pd.DataFrame(rows)
    out = out.merge(df[["country_code", "region_group"]].drop_duplicates(),
                    on="country_code", how="left")
    return out


def run_rq2(wb: pd.DataFrame) -> dict:
    df = prepare_panel(wb)
    df["oil_x_exposure"] = df["brent_yoy"] * df["exposure"] / 100.0  # scaled: per 10%-GDP rent
    x_full = ["oil_x_exposure", "gdp_growth"]

    results: dict = {"n_rows": int(len(df)), "countries": int(df["country_code"].nunique()),
                     "span": f"{int(df['year'].min())}-{int(df['year'].max())}"}

    # ---- PRIMARY: mean-group country-by-country pass-through -------------
    mg = mean_group_slopes(df)
    from scipy import stats as st
    group_summary = {}
    for gname, codes in [("GCC", config.GCC),
                         ("Arab_nonGCC", config.ARAB_NON_GCC),
                         ("Other", [c for c in mg["country_code"]
                                    if c not in config.GCC + config.ARAB_NON_GCC])]:
        sub = mg[mg["country_code"].isin(codes)]
        if len(sub) >= 3:
            b = sub["b_cum"].to_numpy()
            group_summary[gname] = {
                "mean_pass_through": float(b.mean()),
                "se_across_countries": float(b.std(ddof=1) / np.sqrt(len(b))),
                "median": float(np.median(b)),
                "n_countries": int(len(b)),
                "share_positive": float((b > 0).mean()),
            }
    gcc_b = mg[mg["country_code"].isin(config.GCC)]["b_cum"].to_numpy()
    oth_b = mg[~mg["country_code"].isin(config.GCC)]["b_cum"].to_numpy()
    tstat, tp = st.ttest_ind(gcc_b, oth_b, equal_var=False)  # Welch
    results["mean_group"] = {
        "spec": ("per country: Δπ_t = a + b1·brent_yoy_t + b2·brent_yoy_{t-1} + u_t "
                 "(HAC lag 2); pass-through = b1+b2; group estimator = mean of "
                 "country slopes (Pesaran–Smith mean-group logic)"),
        "group_summary": group_summary,
        "gcc_vs_rest": {"welch_t": float(tstat), "p_value": float(tp)},
        "by_country": mg.to_dict(orient="records"),
    }

    # ---- ROBUSTNESS: two-way FE interaction (differential shield) --------
    full = fit_fe(df, x_full)
    boot = bootstrap_beta(df, x_full)
    results["fe_differential"] = {
        "spec": "Δπ = α_i + λ_t + β·(brent_yoy × exposure) + γ·gdp_growth",
        "interpretation": ("year FE absorb the common oil shock; β measures how "
                           "pass-through DIFFERS with oil-rent exposure, not its level"),
        "coef": dict(zip(x_full, full["beta"].tolist())),
        "se_cluster": dict(zip(x_full, full["se"].tolist())),
        "p_cluster": dict(zip(x_full, full["p"].tolist())),
        "boot_ci": {c: [boot["boot_ci_lo"][i], boot["boot_ci_hi"][i]] for i, c in enumerate(x_full)},
        "boot_B": boot["B"],
        "n": full["n"], "clusters": full["clusters"], "r2_within": full["r2_within"],
    }

    # descriptive: oil exposure vs inflation volatility
    desc = (df.groupby(["country_code", "region_group"])
              .agg(exposure=("exposure", "mean"),
                   infl_mean=("d_infl", "mean"),
                   infl_vol=("d_infl", "std"))
              .reset_index())
    results["descriptives"] = desc.to_dict(orient="records")
    results["winsor_bounds"] = list(df.attrs.get("winsor_bounds", (None, None)))
    return results
