# Model Card — MacroPulse v1.0

## Overview
| | |
|---|---|
| **Name** | MacroPulse US inflation nowcasters (`rw`, `ar`, `ar_2003`, `arx`) + mean-group oil pass-through |
| **Version** | 1.0.0 (seed = 42) |
| **Owners** | MacroPulse maintainers |
| **Date** | 2026-12-16 |
| **Primary data** | FRED (US monthly macro, oil) + World Bank WDI (20-country annual panel) |
| **Code** | `src/macropulse/` — models are transparent linear algebra (SVD OLS), no black-box components |

## Intended use
- **In scope:** directional inflation nowcasting (1–12 months) for US-facing
  pricing and hedge discussions; oil pass-through *ranges* for GCC/Arab market
  stress scenarios; country monitoring dashboard for strategy teams.
- **Out of scope / prohibited use:** automated trading; causal claims about
  monetary policy; high-stakes individual-level decisions; use as the sole
  input to any budget without human review; application to countries outside
  the fitted panel without refitting.

## Models
| ID | Description | Estimation | Notes |
|---|---|---|---|
| `rw` | Persistence: ŷ(t+h) = y(t) | none | the benchmark every model must beat |
| `ar` | Direct-h OLS on target lags [1,2,3,12] | 1991-01 → each forecast origin | lag set selected on validation only |
| `ar_2003` | Same as `ar`, sample from 2003-01 | window control | isolates feature value from sample change |
| `arx` | `ar` + PPI YoY, Brent YoY, 10y breakeven, unemployment gap | 2003-01 → origin | expectations variable requires 2003+ |
| mean-group pass-through | per-country Δπ on Brent YoY (+lag), HAC lag 2 | 1990–2025 annual | Pesaran–Smith mean-group logic |
| FE differential | two-way FE interaction (Brent × oil-rent exposure) | same panel | robustness; absorbs common shock via year FE |

## Evaluation (out-of-sample, common-month aligned)
Test window 2022-01 → 2026-11 (contains the inflation surge AND the
disinflation — a genuine regime stress). Full numbers:
[`FINAL_REPORT.md` §4](FINAL_REPORT.md), `results.json`.

| Horizon | Persistence MASE | AR MASE | ARX MASE | ARX 90% PI coverage |
|---|---|---|---|---|
| 1m | 1.84 | 1.75 | 2.14 | 92% |
| 3m | 2.73 | 2.34 | 2.62 | 94% |
| 6m | 3.68 | 2.27 | 2.79 | 96% |
| 12m | 6.40 | 2.38 | 4.61 | 100% |

- Diebold-Mariano (squared + absolute loss, Newey-West, Holm-corrected):
  point-error reductions are large at long horizons (+5.12 pp² at h=12) but
  **not statistically significant** on this window — power limitation stated,
  not hidden.
- Prediction intervals: split-conformal 90%, calibrated on validation only;
  empirical coverage measured with exact Clopper-Pearson CIs (conservative on
  this stressed window).

## Robustness checks (all reported)
- ARX on **core** CPI: MASE 0.99 (h=3), 1.34 (h=12).
- Split test window: 2022–23 surge MASE 3.80 (h=3) vs 2024+ disinflation 1.53 —
  performance is regime-dependent; users must read the window split.
- Lag-set selection performed on validation only (ar_short chosen).
- Δinflation winsorized at 1/99 pct for the panel fit; bounds in results.json.

## Known risks & failure modes
| Risk | Severity | Mitigation |
|---|---|---|
| Regime shift outside training window (e.g., a new shock type) | high | persistence baseline always available; coverage monitoring; degraded-mode guidance in OPERATIONS.md |
| Publisher revisions change historical values | medium | manifest SHA-256 pins vintage; re-runs documented |
| Small samples → wide uncertainty | medium | intervals & p-values always reported; no point-only outputs |
| Misuse as causal estimate | high | report and card state "association, not causation" on every pass-through number |
| Missing publisher data (e.g., 2025-10 US CPI gap) | medium | common-month alignment; no imputation; gap documented in DATA_CARD |

## Monitoring & maintenance
- **Refresh:** monthly (`make data && make all`) after FRED/WDI releases —
  runbook in [`docs/OPERATIONS.md`](../docs/OPERATIONS.md).
- **Drift thresholds:** |ΔMASE| > 0.15 vs previous run, or conformal coverage
  outside [85%, 100%] → review before any downstream use.
- **Review cadence:** quarterly model-card review; annual re-derivation of the
  pass-through panel with the new WDI vintage.
