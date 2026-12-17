# Data Card — MacroPulse v1.0

## Sources (real, public)
| Source | Publisher | Terms | Files | Vintage control |
|---|---|---|---|---|
| FRED (Federal Reserve Bank of St. Louis) | Federal Reserve Bank of St. Louis | FRED terms of use | 11 CSV | URL + UTC + SHA-256 per file |
| World Bank WDI (bulk API v2) | The World Bank Group | CC BY 4.0 | 7 CSV | same |

Every raw file is committed **as downloaded** and fingerprinted in
[`data/raw/manifest.json`](../data/raw/manifest.json) (21 files listed there →
18 current raw files + manifest; stale item-API leftovers from the pre-bulk
fetcher were removed in v1.0.0 and are not part of the data).

## Coverage
| Dataset | Frequency | Span | Shape |
|---|---|---|---|
| US monthly macro (CPI, core CPI, PPI, UNRATE, PAYEMS, FEDFUNDS, DGS10, T10YIE, GASREGW) | monthly (daily/weeklies → month-mean) | 1990-01 … 2026-12 | 444 × 14 |
| Oil (WTI, Brent) | monthly (from daily) | 1990-01 … 2026-12 | 444 × 4 |
| Country panel (20 countries × 7 indicators) | annual | 1990 … 2025 | 720 × 12 |

Countries: **GCC** — Saudi Arabia, UAE, Qatar, Kuwait, Oman, Bahrain ·
**Arab (non-GCC)** — Egypt, Morocco, Jordan · **Comparators** — US, UK,
Germany, France, Japan, China, India, Brazil, South Africa, Indonesia, Turkiye.

## Variable definitions
| Variable | Source series | Definition / unit | Label |
|---|---|---|---|
| `cpi_yoy` | CPIAUCSL | CPI inflation, YoY % change of the index | real, NSA-derived |
| `core_cpi_yoy` | CPILFESL | Core CPI inflation, YoY % | real |
| `ppi_yoy` | PPIACO | PPI all commodities, YoY % | real (nominal-price index growth) |
| `brent_yoy`, `wti_yoy` | DCOILBRENTEU, DCOILWTICO | Spot price, USD/bbl; YoY % change | nominal USD |
| `t10yie` | T10YIE | 10y breakeven inflation expectations, % | expectation, not realized |
| `unrate_gap` | UNRATE | Unemployment minus its trailing 10y mean, pp | labor slack |
| `inflation_cpi` | FP.CPI.TOTL.ZG | CPI inflation, annual % (WDI) | real |
| `oil_rents_gdp` | NY.GDP.PETR.RT.ZS | Oil rents, % of GDP | structural exposure |
| `brent_usd` | DCOILBRENTEU | Brent annual mean, USD | nominal |

## Known gaps and quirks (documented, never imputed)
1. **US CPI for 2025-10 is missing** in this vintage (the October 2025
   US federal-shutdown publication disruption). No value is filled; all model
   comparisons use *common* test months (n = 51/50/47/44 for h = 1/3/6/12).
2. **UAE inflation coverage = 50%, Oman = 69%** within 1990–2025 (real WDI
   gaps). Regression rows require complete data; the dashboard shows "latest
   available year", which for these countries may lag.
3. **Hyperinflation episodes are real and retained in raw data** (Brazil
   1988–94 peaked near 2,950% YoY; these rows lie outside the 1990–2025 panel
   window but Brazil 1990–92 remains). Estimation winsorizes Δinflation at the
   1st/99th percentile (bounds recorded in results.json).
4. **FP.CPI.TOTL (CPI index level) was excluded** at this vintage: the
   publisher's bulk export returns HTTP 502 and the item API is unavailable
   for 5/20 countries. No analysis depends on it. This is a deliberate,
   documented scope decision — see `config.py` notes.
5. **Daily/weekly series are averaged to calendar months** (documented in
   `data_prepare.load_fred_series`); monthly series pass through unchanged.
6. **Publisher revisions**: re-downloading later may legitimately differ from
   the committed files. Compare `manifest.json` SHA-256 values before
   overwriting; treat a mismatch as a new data vintage, not an error.

## Validation gates (machine-checked, `data/processed/validation_report.json`)
| Check | Contract | Status |
|---|---|---|
| us_monthly_index_unique | one row per month | PASS |
| us_cpi_yoy_range | within [−8%, 22%] historical bounds | PASS |
| us_no_future_dates | no observations beyond release horizon | PASS |
| oil_positive_prices | WTI/Brent > 5 USD | PASS |
| wb_key_unique | unique country-year keys | PASS |
| wb_inflation_range | within [−50%, 3200%] (hyperinflation admitted) | PASS |
| gcc_coverage | each GCC country ≥ 50% inflation coverage in window | PASS (UAE 50%, Oman 69% — gaps reported) |

## Licensing & attribution
Processed datasets inherit publisher terms: FRED terms of use; World Bank CC
BY 4.0 (attribution required for redistribution). Raw files in `data/raw/`
are redistributed for reproducibility with source URLs recorded.
