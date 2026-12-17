"""Publication-quality figures. Colorblind-safe palette, fixed DPI, no chartjunk."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import config  # noqa: E402

CB = ["#0173B2", "#DE8F05", "#029E73", "#D55E00", "#CC78BC", "#CA9161", "#56B4E9", "#949494"]
plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 150, "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "legend.frameon": False,
})


def _save(fig, name: str) -> str:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    path = config.FIGURES / name
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return str(path.relative_to(config.ROOT))


def fig1_nowcast(us: pd.DataFrame, wf_arx: dict) -> str:
    fig, ax = plt.subplots(figsize=(8, 3.6))
    y = us["cpi_yoy"].dropna()
    idx = pd.to_datetime(wf_arx["index"])
    ax.plot(y.index, y.values, color=CB[0], lw=1.4, label="US CPI inflation, YoY (actual)")
    order = np.argsort(idx)
    ax.fill_between(idx[order], wf_arx["pi_lo"][order], wf_arx["pi_hi"][order],
                    color=CB[1], alpha=0.25, label="90% conformal interval (h=3)")
    ax.plot(idx[order], wf_arx["y_pred"][order], color=CB[1], lw=1.6,
            label="ARX nowcast, h=3 months (test window)")
    ax.axvline(pd.Timestamp(config.US_VAL_END), color="grey", ls="--", lw=1)
    ax.text(pd.Timestamp(config.US_VAL_END), ax.get_ylim()[1] * 0.92,
            "  test window →", color="grey", fontsize=8)
    ax.set_ylabel("% YoY"); ax.set_title("Figure 1 — US inflation: walk-forward nowcast vs actual")
    ax.legend(loc="upper left", fontsize=8)
    return _save(fig, "fig1_us_nowcast.png")


def fig2_accuracy(metrics: dict) -> str:
    models = ["rw", "ar", "arx"]
    labels = {"rw": "Persistence", "ar": "Direct AR", "arx": "Direct ARX"}
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    width = 0.25
    xs = np.arange(len(config.HORIZONS))
    for i, m in enumerate(models):
        vals = [metrics[m][h]["test"]["mase"] for h in config.HORIZONS]
        ax.bar(xs + (i - 1) * width, vals, width, label=labels[m], color=CB[i])
    ax.axhline(1.0, color="black", lw=1, ls="--")
    ax.text(0.02, 1.02, "MASE = 1: no better than naive", transform=ax.get_yaxis_transform(),
            fontsize=7.5)
    ax.set_xticks(xs, [f"h={h}" for h in config.HORIZONS])
    ax.set_ylabel("MASE (test window)")
    ax.set_title("Figure 2 — Out-of-sample accuracy by horizon (lower is better)")
    ax.legend(fontsize=8)
    return _save(fig, "fig2_accuracy.png")


def fig3_coverage(metrics: dict) -> str:
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    models = ["rw", "ar", "arx"]
    labels = {"rw": "Persistence", "ar": "Direct AR", "arx": "Direct ARX"}
    width = 0.25
    xs = np.arange(len(config.HORIZONS))
    for i, m in enumerate(models):
        cov, lo, hi = [], [], []
        for h in config.HORIZONS:
            c = metrics[m][h]["test"]["coverage"]
            l, u = metrics[m][h]["test"]["coverage_ci"]
            cov.append(100 * c); lo.append(100 * (c - l)); hi.append(100 * (u - c))
        ax.bar(xs + (i - 1) * width, cov, width, label=labels[m], color=CB[i],
               yerr=np.array([lo, hi]), capsize=2.5, error_kw={"lw": 0.8})
    ax.axhline(90, color="black", lw=1, ls="--")
    ax.text(0.02, 91, "nominal 90%", transform=ax.get_yaxis_transform(), fontsize=7.5)
    ax.set_xticks(xs, [f"h={h}" for h in config.HORIZONS])
    ax.set_ylabel("empirical coverage (%)")
    ax.set_title("Figure 3 — Prediction-interval coverage with exact 95% binomial CIs")
    ax.legend(fontsize=8)
    return _save(fig, "fig3_coverage.png")


def fig4_oil_inflation(df: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for i, (g, color) in enumerate(zip(["GCC", "Arab (non-GCC)", "Other"], CB[:3])):
        sub = df[df["region_group"] == ("Arab (non-GCC)" if g.startswith("Arab") else g)]
        ax.scatter(sub["brent_yoy"], sub["d_infl"], s=14, alpha=0.55, color=color, label=g)
    ax.axhline(0, color="grey", lw=0.8); ax.axvline(0, color="grey", lw=0.8)
    ax.set_xlabel("Brent price change, YoY (%)")
    ax.set_ylabel("Δ inflation (pp, YoY)")
    ax.set_title("Figure 4 — Oil shocks vs inflation changes, 20 countries (annual)")
    ax.legend(fontsize=8)
    return _save(fig, "fig4_oil_inflation.png")


def fig5_coefs(rq2: dict) -> str:
    groups = rq2["mean_group"]["group_summary"]
    names = list(groups.keys())
    vals = [groups[g]["mean_pass_through"] for g in names]
    ses = [groups[g]["se_across_countries"] for g in names]
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    y = np.arange(len(names))
    ax.barh(y, vals, xerr=1.96 * np.array(ses), color=CB[:len(names)],
            height=0.5, capsize=3, error_kw={"lw": 0.9})
    ax.axvline(0, color="black", lw=1)
    ax.set_yticks(y, names)
    ax.set_xlabel("mean-group pass-through: Δinflation pp per 1 pp Brent YoY")
    ax.set_title("Figure 5 — Oil pass-through by group (mean-group slopes, 95% CI)")
    return _save(fig, "fig5_pass_through.png")


def fig6_scenarios(scen: dict) -> str:
    t = pd.DataFrame(scen["scenario_table"])
    t = t[t["brent_shock_pct"] > 0]
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    for i, g in enumerate(t["group"].unique()):
        sub = t[t["group"] == g]
        x = sub["brent_shock_pct"].to_numpy()
        y = sub["inflation_impact_pp"].to_numpy()
        lo = sub["ci_lo_pp"].to_numpy(); hi = sub["ci_hi_pp"].to_numpy()
        ax.plot(x, y, marker="o", color=CB[i], label=g)
        ax.fill_between(x, lo, hi, color=CB[i], alpha=0.18)
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xlabel("Brent price shock over 12 months (%)")
    ax.set_ylabel("estimated inflation impact (pp)")
    ax.set_title("Figure 6 — Scenario: Brent upside shocks → inflation impact (95% CI)")
    ax.legend(fontsize=8)
    return _save(fig, "fig6_scenarios.png")
