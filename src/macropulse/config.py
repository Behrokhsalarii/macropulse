"""MacroPulse — configuration.

All tunables live here so that a reviewer can see every assumption in one place.
Paths are relative to the repository root so the project runs anywhere.
"""
from __future__ import annotations

import os
from pathlib import Path

# --- paths -----------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
MANIFEST = DATA_RAW / "manifest.json"

# --- reproducibility -------------------------------------------------------
SEED = 42
DOWNLOAD_STAMP = "downloaded_at_utc"  # key used inside the manifest

# --- FRED series (monthly; source: Federal Reserve Bank of St. Louis) ------
FRED_SERIES = {
    "CPIAUCSL": "US CPI, all urban consumers, index 1982-84=100 (NSA)",
    "CPILFESL": "US CPI less food & energy, index 1982-84=100 (NSA)",
    "PPIACO": "US PPI, all commodities, index 1982=100 (NSA)",
    "UNRATE": "US civilian unemployment rate, percent (SA)",
    "PAYEMS": "US all employees, total nonfarm, thousands (SA)",
    "FEDFUNDS": "Effective federal funds rate, percent (SA)",
    "DGS10": "10-year Treasury constant maturity yield, percent",
    "T10YIE": "10-year breakeven inflation expectation, percent",
    "GASREGW": "US regular gasoline retail price, USD/gallon (weekly, averaged to month)",
    "DCOILWTICO": "Crude oil WTI spot price, USD/barrel (daily, averaged to month)",
    "DCOILBRENTEU": "Crude oil Brent spot price, USD/barrel (daily, averaged to month)",
}
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
FRED_START = "1990-01-01"

# --- World Bank (annual; source: World Bank Open Data, WDI) ----------------
WB_COUNTRIES = {
    "SAU": "Saudi Arabia", "ARE": "United Arab Emirates", "QAT": "Qatar",
    "KWT": "Kuwait", "OMN": "Oman", "BHR": "Bahrain",
    "EGY": "Egypt, Arab Rep.", "MAR": "Morocco", "JOR": "Jordan",
    "TUR": "Turkiye", "GBR": "United Kingdom", "DEU": "Germany",
    "FRA": "France", "JPN": "Japan", "CHN": "China", "IND": "India",
    "BRA": "Brazil", "ZAF": "South Africa", "IDN": "Indonesia",
    "USA": "United States",
}
GCC = ["SAU", "ARE", "QAT", "KWT", "OMN", "BHR"]
ARAB_NON_GCC = ["EGY", "MAR", "JOR"]
WB_INDICATORS = {
    "FP.CPI.TOTL.ZG": "Inflation, consumer prices (annual %)",
    # NOTE: "FP.CPI.TOTL" (CPI index level) is deliberately excluded: at this
    # data vintage the publisher's bulk export returns HTTP 502 and the
    # item-level API is unavailable for 5/20 countries. No analysis depends on
    # it (inflation rates come from FP.CPI.TOTL.ZG). Documented in DATA_CARD.
    "NY.GDP.MKTP.KD.ZG": "GDP growth (annual %)",
    "NY.GDP.PCAP.CD": "GDP per capita (current US$)",
    "SL.UEM.TOTL.ZS": "Unemployment, total (% of labor force, ILO modeled)",
    "NE.EXP.GNFS.ZS": "Exports of goods & services (% of GDP)",
    "NY.GDP.PETR.RT.ZS": "Oil rents (% of GDP)",
    "PA.NUS.FCRF": "Official exchange rate (LCU per US$, period average)",
}
# Analysis window for the annual panel (bulk exports contain the full
# 1960–2025 history; the project window starts with modern macro regimes).
WB_PANEL_YEARS = (1990, 2025)
# Bulk export: one ZIP per indicator containing all countries (the item-level
# country/indicator API throttles burst traffic — see data_fetch.py notes).
WB_BULK_URL = "https://api.worldbank.org/v2/en/indicator/{ind}?downloadformat=csv"

# --- analysis windows ------------------------------------------------------
US_TRAIN_END = "2016-12-01"   # estimation window ends here
US_VAL_END = "2021-12-01"     # validation window (model selection) ends here
# test window: 2022-01 .. end of sample (contains the 2022 inflation surge and
# the disinflation phase — a genuine regime shift, ideal for honest evaluation)
HORIZONS = (1, 3, 6, 12)
CONFORMAL_ALPHA = 0.10        # 90% prediction intervals
DM_LAG_OVERLAP = "h-1"        # Newey-West lag for Diebold-Mariano at horizon h
SIGNIF = 0.05

# --- scenario engine -------------------------------------------------------
SCENARIO_SHOCKS = (-0.20, -0.10, 0.10, 0.20)   # Brent price change over 12 months
