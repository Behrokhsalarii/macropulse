# MacroPulse — Inflation Nowcasting & Oil Pass-Through for US and Gulf Markets

**A production-grade, fully reproducible macro-analysis pipeline on real data
(FRED + World Bank WDI): out-of-sample inflation nowcasting, panel
econometrics with clustered uncertainty, and oil-shock scenarios built for
pricing and strategy decisions at US and Gulf companies.**

[![CI](https://img.shields.io/badge/CI-GitHub_Actions-blue)](.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Data: FRED%20%2B%20World%20Bank](https://img.shields.io/badge/data-FRED%20%2B%20World%20Bank%20WDI-orange)](data/raw/manifest.json)
[![Reproducible](https://img.shields.io/badge/reproducible-seed%2042%20%7C%20SHA--256%20manifest-informational)](reports/DATA_CARD.md)

---

## Why this project exists (the business problem)

Inflation surprises force **reactive** decisions: pricing cadence, wage
budgets, input-cost hedging, market-entry timing. For companies operating
across the US and the Gulf, three questions decide money:

| # | Question | Decision owner | This project's answer |
|---|---|---|---|
| RQ1 | Where is US CPI inflation heading in 1–12 months — and can a transparent model beat the naive "nothing changes" forecast **out of sample**? | Pricing committee / treasury | Direct AR models cut persistence's squared error substantially at long horizons (Δloss **+5.1 pp²** at h=12), with honest significance caveats — see [report §4](reports/FINAL_REPORT.md) |
| RQ2 | How strongly do oil-price swings pass through to consumer inflation — and does Gulf exposure change the answer? | CFO / strategy (GCC) | Mean-group pass-through per 1 pp Brent YoY: **GCC +0.029 pp** (SE 0.009) · **Arab non-GCC +0.037** (SE 0.005) · other markets **+0.020** (SE 0.005) — see [report §5](reports/FINAL_REPORT.md) |
| RQ3 | If Brent moves ±10–20% over 12 months, what happens to inflation in each market, **with a range**? | Finance & procurement | +20% Brent ⇒ **GCC +0.58 pp** [0.24, 0.92] · **Arab non-GCC +0.74 pp** [0.55, 0.93] — see [report §6](reports/FINAL_REPORT.md) |

> Every number in this repository is generated from real, fingerprinted
> publisher data by `make all`. Nothing is hand-copied. Where evidence is
> weak, the report says so.

## Key results at a glance

**RQ1 — US inflation nowcasting** (test window 2022-01 → 2026-11, the surge +
disinflation regime; common-month aligned; MASE denominator = in-sample naive):

| Horizon | Persistence MASE | Direct AR MASE | ARX MASE | AR Δloss vs naive (DM, Holm p) |
|---|---|---|---|---|
| 1m | 1.84 | 1.75 | 2.14 | not significant |
| 3m | 2.73 | 2.34 | 2.62 | not significant |
| 6m | 3.68 | 2.27 | 2.79 | not significant |
| 12m | 6.40 | **2.38** | 4.61 | +5.12 pp² (p=0.13, power-limited) |

- **Honest finding:** no model clears significance after Holm correction on
  44–51 stressed test months — large point-error reductions, limited power.
  We report both, and the report explains exactly why (fat-tailed error
  differentials during the 2022 surge).
- **ARX (oil/PPI/expectations/unemployment drivers) does not beat plain AR** —
  an out-of-sample result that stops the project from shipping unneeded
  complexity.
- Prediction intervals (90%, split-conformal) are conservative on this window
  (92–100% empirical coverage, exact binomial CIs reported).

**RQ2 — oil pass-through** (mean-group, per-country HAC regressions on
1990–2025 WDI panel, 20 countries incl. 6 GCC + Egypt/Morocco/Jordan):

```
GCC          +0.029 pp Δπ per 1 pp Brent YoY   (SE 0.009, 6/6 positive)
Arab non-GCC +0.037                             (SE 0.005, 3/3 positive)
Other        +0.020                             (SE 0.005, 82% positive)
```

The 2022 episode is the intuition: Brent importer economies (Egypt, Turkiye,
US) recorded far higher inflation than pegged GCC economies. A two-way
fixed-effects robustness (year effects absorb the common shock) confirms the
**shielding role of oil rents**.

## Quickstart

```bash
git clone https://github.com/<you>/macropulse.git && cd macropulse
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

make data        # download real data (resumable) + fingerprint manifest
make analyze     # validate → backtest → panel econometrics → scenarios
make report      # figures + reports/FINAL_REPORT.md + results.json
make test        # unit tests
make all         # everything, end to end
# or: bash scripts/reproduce.sh
```

Offline reproduction: raw data is **committed** in `data/raw/` — `make analyze`
works without network access.

## What's inside

```
macropulse/
├── README.md                  ← you are here
├── data/
│   ├── raw/                   real publisher data (committed) + manifest.json (SHA-256, URLs, UTC)
│   └── processed/             tidy panels + validation_report.json (machine-checked gates)
├── src/macropulse/
│   ├── config.py              every tunable & assumption in one place
│   ├── data_fetch.py          resumable fetchers, degraded-mode fallbacks, fingerprinting
│   ├── data_prepare.py        raw → validated tidy panels (data-contract gates)
│   ├── features.py            direct-horizon supervised design (no leakage)
│   ├── models.py              persistence baseline + transparent OLS (SVD)
│   ├── evaluation.py          walk-forward, MASE/WMAPE, conformal PIs, Diebold-Mariano + Holm
│   ├── analysis_rq2.py        mean-group pass-through + two-way FE + clustered SE + bootstrap
│   ├── scenario.py            Brent-shock scenario engine + decision dashboard
│   ├── figures.py             publication figures (colorblind-safe)
│   └── run_all.py             orchestrator: numbers → results.json → generated report
├── tests/test_core.py         offline, deterministic unit tests
├── reports/
│   ├── FINAL_REPORT.md        full analytical report (all numbers generated)
│   ├── MODEL_CARD.md          intended use, limits, monitoring
│   ├── DATA_CARD.md           sources, vintages, known gaps
│   ├── SELF_ASSESSMENT.md     evidence-anchored rubric scorecard
│   ├── results.json           machine-readable results
│   └── figures/*.png
├── docs/OPERATIONS.md         refresh runbook, monitoring, degraded mode
├── Makefile · Dockerfile · requirements.txt · .github/workflows/ci.yml
└── LICENSE (MIT) · CITATION.cff
```

## Data sources (real, public, fingerprinted)

| Source | Content | Frequency | Files |
|---|---|---|---|
| **FRED** — Federal Reserve Bank of St. Louis | US CPI & core CPI, PPI, unemployment, payrolls, fed funds, 10y yield, 10y breakeven inflation expectations, gasoline price, WTI & Brent spot | monthly (daily/weekly → month-mean) | 11 |
| **World Bank WDI** (bulk API v2) | CPI inflation, GDP growth, GDP per capita, unemployment, exports %GDP, oil rents %GDP, official FX — 20 countries (US, UK, DE, FR, JP, CN, IN, BR, ZA, ID, TR + 6 GCC + EG/MA/JO) | annual | 7 |

Every file carries a **SHA-256 fingerprint, source URL and UTC download
timestamp** in [`data/raw/manifest.json`](data/raw/manifest.json). Known
publisher gaps (e.g., the missing 2025-10 US CPI release in this vintage) are
**documented and never imputed** — see [DATA_CARD](reports/DATA_CARD.md).

## Methodology in one paragraph

US CPI inflation (YoY) is forecast at 1/3/6/12-month horizons with **direct**
horizon regressions (persistence baseline, direct AR, ARX with macro drivers),
walk-forward with expanding monthly refits, strictly time-ordered
train/validation/test windows. Intervals are **split-conformal** (90%),
calibrated on validation residuals and *measured* on test with exact
Clopper-Pearson CIs. Model comparison uses **Diebold-Mariano** tests (squared
and absolute loss) with Newey-West variance and **Holm-Bonferroni** correction
across the full family. Oil pass-through is estimated **country-by-country**
(mean-group logic, Pesaran–Smith) with HAC errors and tested across groups;
a two-way fixed-effects panel with clustered SEs and country bootstrap is the
robustness layer. Hyperinflation episodes are retained in raw data and
winsorized (1/99) only at the estimation step, with bounds recorded.

## Production readiness

- **Deterministic:** seed = 42, pinned requirements, generated report (no hand
  edits), `make all` reproduces every table and figure.
- **Resilient:** fetcher resumes on failure, degrades to an alternative API
  path when a publisher bulk export is down, and records known gaps instead of
  failing silently.
- **Tested & CI'd:** offline unit tests (feature algebra, OLS recovery on a
  known AR(1), conformal coverage, DM power, FE interaction recovery),
  GitHub Actions workflow, Dockerfile.
- **Operable:** [`docs/OPERATIONS.md`](docs/OPERATIONS.md) — refresh cadence,
  drift thresholds, alerting owners, incident playbook.

## Honest limitations (short list)

1. Association ≠ causation — pass-through estimates are not structural.
2. 20 countries and 44–51 stressed test months limit inference power; both
   points are quantified in the report.
3. Publisher revisions can legitimately change re-runs; the manifest pins the
   vintage used here.
4. Linear models are deliberate (transparency, auditability) — they will miss
   regime shifts outside the training window.

Full list with severity: [FINAL_REPORT.md §8](reports/FINAL_REPORT.md).

## Citation

```bibtex
@software{macropulse2026,
  title  = {MacroPulse: Inflation Nowcasting & Oil Pass-Through for US and Gulf Markets},
  author = {MacroPulse Project},
  year   = {2026},
  version = {1.0.0},
  url    = {https://github.com/<you>/macropulse}
}
```

## License

MIT — see [LICENSE](LICENSE). Data remains under the terms of its publishers
(FRED terms of use; World Bank CC BY 4.0).
