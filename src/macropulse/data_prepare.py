"""Data preparation — raw files to validated tidy panels.

Three processed datasets:
  panel_us_macro.csv   monthly US macro (FRED), 1990-01 .. latest
  panel_oil.csv        monthly Brent/WTI (averaged from daily)
  panel_wb.csv         annual country panel (World Bank WDI)

Every transformation is a named, testable function. The validation checks at
the bottom produce data/processed/validation_report.json — the same idea as a
data-contract gate: the pipeline refuses to continue silently on violated
contracts (duplicate keys, out-of-range values, broken dates).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .utils import get_logger, write_json

log = get_logger("macropulse.data_prepare")

VALIDATION: list[dict] = []


def _check(name: str, ok: bool, detail: str) -> None:
    VALIDATION.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})
    (log.info if ok else log.error)("%s — %s", name, detail)


# ---------------------------------------------------------------- FRED ----
def load_fred_series(sid: str) -> pd.Series:
    """Load one FRED CSV as a monthly Series.

    Daily/weekly series are aggregated to calendar-month means BEFORE
    reindexing — several observations per month would otherwise create
    duplicate labels. Monthly series pass through unchanged (mean of one).
    """
    df = pd.read_csv(config.DATA_RAW / f"fred_{sid}.csv", parse_dates=["observation_date"])
    df = df.rename(columns={"observation_date": "date", sid: sid})
    df[sid] = pd.to_numeric(df[sid], errors="coerce")
    s = df.set_index("date")[sid].dropna()
    monthly = s.groupby(pd.DatetimeIndex(s.index).to_period("M")).mean()
    monthly.index = monthly.index.to_timestamp()
    return monthly.asfreq("MS")


def build_us_macro() -> pd.DataFrame:
    cols = ["CPIAUCSL", "CPILFESL", "PPIACO", "UNRATE", "PAYEMS",
            "FEDFUNDS", "DGS10", "T10YIE", "GASREGW"]
    data = {c: load_fred_series(c) for c in cols}
    df = pd.DataFrame(data)
    df.index.name = "date"
    # derived, labelled variables (docs/RULES: never mix nominal/real silently)
    df["cpi_yoy"] = 100 * (df["CPIAUCSL"] / df["CPIAUCSL"].shift(12) - 1)
    df["core_cpi_yoy"] = 100 * (df["CPILFESL"] / df["CPILFESL"].shift(12) - 1)
    df["ppi_yoy"] = 100 * (df["PPIACO"] / df["PPIACO"].shift(12) - 1)
    df["payems_yoy"] = 100 * (df["PAYEMS"] / df["PAYEMS"].shift(12) - 1)
    df["unrate_gap"] = df["UNRATE"] - df["UNRATE"].rolling(120, min_periods=60).mean()
    df["t10yie"] = df["T10YIE"]  # lowercase alias used by the feature layer
    return df


def build_oil() -> pd.DataFrame:
    wti = load_fred_series("DCOILWTICO")
    brent = load_fred_series("DCOILBRENTEU")
    df = pd.DataFrame({"wti": wti, "brent": brent})
    df["brent_yoy"] = 100 * (df["brent"] / df["brent"].shift(12) - 1)
    df["wti_yoy"] = 100 * (df["wti"] / df["wti"].shift(12) - 1)
    df.index.name = "date"
    return df


# --------------------------------------------------------- World Bank ----
def load_wb_indicator(ind: str) -> pd.DataFrame:
    """One WDI indicator -> tidy DataFrame. Two raw shapes are supported:

    1. bulk export CSV (wb_{IND}.csv, wide: years as columns, 4 header rows) —
       the normal path;
    2. per-country item-API JSON (wb_{CODE}_{IND}.json) — degraded-mode path
       used when a bulk export is unavailable server-side.
    """
    path = config.DATA_RAW / f"wb_{ind.replace('.', '_')}.csv"
    if path.exists() and path.stat().st_size > 1000:
        wide = pd.read_csv(path, skiprows=4)
        wide = wide[wide["Country Code"].isin(config.WB_COUNTRIES)]
        year_cols = [c for c in wide.columns if str(c).isdigit()]
        tidy = wide.melt(id_vars=["Country Code"], value_vars=year_cols,
                         var_name="year", value_name="value")
        tidy["country_code"] = tidy["Country Code"]
        tidy["country"] = tidy["country_code"].map(config.WB_COUNTRIES)
        tidy["year"] = tidy["year"].astype(int)
        tidy["value"] = pd.to_numeric(tidy["value"], errors="coerce")
        return tidy[["country_code", "country", "year", "value"]]

    frames = []  # degraded mode
    missing = []
    for code in config.WB_COUNTRIES:
        jpath = config.DATA_RAW / f"wb_{code}_{ind.replace('.', '_')}.json"
        if not jpath.exists():
            missing.append(code)
            continue
        rows = json_load(jpath)[1] or []
        for r in rows:
            frames.append({"country_code": code,
                           "country": config.WB_COUNTRIES[code],
                           "year": int(r["date"]),
                           "value": None if r["value"] is None else float(r["value"])})
    if missing:
        import logging
        logging.getLogger("macropulse.data_prepare").warning(
            "indicator %s (item-API mode): %d countries unavailable at publisher: %s",
            ind, len(missing), missing)
    return pd.DataFrame(frames)


def json_load(path: Path):
    import json
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_wb_panel() -> pd.DataFrame:
    frames = []
    for ind, col in [
        ("FP.CPI.TOTL.ZG", "inflation_cpi"),
        ("NY.GDP.MKTP.KD.ZG", "gdp_growth"), ("NY.GDP.PCAP.CD", "gdp_pc_usd"),
        ("SL.UEM.TOTL.ZS", "unemployment"), ("NE.EXP.GNFS.ZS", "exports_gdp"),
        ("NY.GDP.PETR.RT.ZS", "oil_rents_gdp"), ("PA.NUS.FCRF", "fx_lcus_per_usd"),
    ]:
        t = load_wb_indicator(ind).rename(columns={"value": col})
        frames.append(t)
    panel = frames[0]
    for f in frames[1:]:
        panel = panel.merge(f, on=["country_code", "country", "year"], how="outer")
    lo, hi = config.WB_PANEL_YEARS
    panel = panel[(panel["year"] >= lo) & (panel["year"] <= hi)]
    panel = panel.sort_values(["country_code", "year"]).reset_index(drop=True)
    panel["region_group"] = panel["country_code"].map(lambda c: (
        "GCC" if c in config.GCC else
        "Arab (non-GCC)" if c in config.ARAB_NON_GCC else "Other"))
    # Brent annual mean for the oil pass-through regression
    oil = build_oil()
    brent_annual = oil["brent"].groupby(oil.index.year).mean().rename("brent_usd")
    panel = panel.merge(brent_annual, left_on="year", right_index=True, how="left")
    panel["brent_yoy"] = 100 * (panel["brent_usd"] / panel.groupby("country_code")["brent_usd"].shift(1) - 1)
    return panel


# ---------------------------------------------------------- validation ----
def run_validation(us: pd.DataFrame, oil: pd.DataFrame, wb: pd.DataFrame) -> None:
    VALIDATION.clear()
    _check("us_monthly_index_unique", us.index.is_unique,
           f"rows={len(us)} span={us.index.min():%Y-%m}..{us.index.max():%Y-%m}")
    cpi = us["cpi_yoy"].dropna()
    _check("us_cpi_yoy_range", bool(cpi.between(-8, 22).all()),
           f"min={cpi.min():.2f} max={cpi.max():.2f} (historical bounds sanity)")
    _check("us_no_future_dates", bool(us.index.max() <= pd.Timestamp.today() + pd.offsets.MonthEnd(3)),
           f"last={us.index.max():%Y-%m-%d}")
    _check("oil_positive_prices", bool((oil[["wti", "brent"]].dropna() > 5).all().all()),
           f"brent min={oil['brent'].min():.2f} max={oil['brent'].max():.2f}")
    key = wb[["country_code", "year"]]
    _check("wb_key_unique", not key.duplicated().any(), f"rows={len(wb)} countries={wb['country_code'].nunique()}")
    infl = wb["inflation_cpi"].dropna()
    # Sanity bounds admit genuine hyperinflation episodes (e.g. Brazil
    # 1990–94 reached ~2,950% YoY). Values are kept raw — analysis-level
    # winsorization happens explicitly in analysis_rq2, not here.
    _check("wb_inflation_range", bool(infl.between(-50, 3200).all()),
           f"min={infl.min():.1f} max={infl.max():.1f} (hyperinflation episodes admitted)")
    gcc_cov = wb[wb["country_code"].isin(config.GCC)]["inflation_cpi"].notna().groupby(
        wb[wb["country_code"].isin(config.GCC)]["country_code"]).mean()
    _check("gcc_coverage", bool((gcc_cov >= 0.5).all()),
           "GCC inflation coverage within window: "
           + ", ".join(f"{k}={v:.0%}" for k, v in gcc_cov.items()))
    write_json(config.DATA_PROC / "validation_report.json", VALIDATION)
    failed = [c for c in VALIDATION if c["status"] == "FAIL"]
    if failed:
        raise RuntimeError(f"data validation failed: {[c['check'] for c in failed]}")


def main() -> None:
    config.DATA_PROC.mkdir(parents=True, exist_ok=True)
    log.info("building US monthly macro panel ...")
    us = build_us_macro()
    log.info("building oil panel ...")
    oil = build_oil()
    log.info("building World Bank annual panel ...")
    wb = build_wb_panel()
    run_validation(us, oil, wb)
    us.to_csv(config.DATA_PROC / "panel_us_macro.csv")
    oil.to_csv(config.DATA_PROC / "panel_oil.csv")
    wb.to_csv(config.DATA_PROC / "panel_wb.csv", index=False)
    log.info("processed panels written: us=%d oil=%d wb=%d rows", len(us), len(oil), len(wb))


if __name__ == "__main__":
    main()
