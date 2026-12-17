"""RQ3 — scenario engine and decision dashboard.

Translates the RQ2 *mean-group* pass-through into the unit a pricing committee
uses: "if Brent moves x% over 12 months, how much does CPI inflation move in
each market, with what range?" The mean-group slope has a clean level
interpretation (pp Δπ per 1 pp Brent YoY); the FE interaction from RQ2 is a
differential-shield robustness result and is reported separately.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def run_scenarios(wb: pd.DataFrame, rq2: dict) -> dict:
    mg = rq2["mean_group"]["group_summary"]

    rows = []
    for gname, s in mg.items():
        b = s["mean_pass_through"]
        se = s["se_across_countries"]
        for shock in config.SCENARIO_SHOCKS:
            shock_pp = 100 * shock                      # Brent % change over 12m
            central = b * shock_pp
            lo = (b - 1.96 * se) * shock_pp
            hi = (b + 1.96 * se) * shock_pp
            rows.append({
                "group": gname, "mean_oil_rents_gdp": round(float(
                    wb[wb["country_code"].isin(
                        config.GCC if gname == "GCC" else
                        config.ARAB_NON_GCC if gname == "Arab_nonGCC" else
                        [c for c in wb["country_code"].unique()
                         if c not in config.GCC + config.ARAB_NON_GCC])]
                    .dropna(subset=["oil_rents_gdp"])
                    .groupby("country_code")["oil_rents_gdp"].mean().mean()), 1),
                "brent_shock_pct": round(100 * shock),
                "inflation_impact_pp": round(central, 2),
                "ci_lo_pp": round(min(lo, hi), 2), "ci_hi_pp": round(max(lo, hi), 2),
            })
    scenario_table = pd.DataFrame(rows)

    # decision dashboard: latest available year per country
    latest = (wb.sort_values("year").groupby("country_code").tail(1)
                [["country_code", "country", "region_group", "year",
                  "inflation_cpi", "gdp_growth", "oil_rents_gdp", "brent_yoy"]])
    latest = latest.copy()
    latest["alert"] = np.where(latest["inflation_cpi"] > 10, "HIGH INFLATION",
                       np.where(latest["inflation_cpi"] < 0, "DEFLATION RISK",
                       np.where(latest["gdp_growth"] < 0, "RECESSION WATCH", "stable")))
    latest = latest.astype(object).where(pd.notna(latest), None)  # JSON-safe
    return {"scenario_table": scenario_table.to_dict(orient="records"),
            "dashboard": latest.to_dict(orient="records"),
            "mean_group_summary": mg}
