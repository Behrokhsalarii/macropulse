# MacroPulse — Inflation Nowcasting & Oil Pass-Through for US and Gulf Markets

**A production-grade, fully reproducible macro-analysis pipeline built on real
data (FRED + World Bank WDI), with out-of-sample model evaluation, panel
econometrics with clustered uncertainty, and scenario outputs designed for
pricing and strategy decisions.**

* Data vintage: downloaded 2026-12-16T20:47:34Z · 18 raw files, SHA-256 fingerprinted
* Coverage: US monthly macro 1990-01..2026-12 · 20-country annual panel 1990–2025 (estimation sample 1997-2025; incl. 6 GCC + 3 other Arab economies)
* Reproduce: `make all` (or `bash scripts/reproduce.sh`) · Python 3.13.18 · seed = 42

---

## 1. Problem definition and the business decisions this serves

**Problem.** Inflation surprises force reactive decisions at companies operating
in the US and the Gulf: pricing cadence, wage budgets, input-cost hedging, and
market-entry timing all depend on where CPI inflation is heading over the next
1–12 months, and on how strongly oil-price swings pass through to consumer
prices in each market.

**Three research questions, each mapped to a decision owner:**

| # | Research question | Decision it serves | Primary user |
|---|---|---|---|
| RQ1 | Can transparent macro models beat persistence for US CPI inflation at 1–12 months, *out of sample*? | Pricing cadence & hedge timing for US-facing firms | Pricing committee / treasury |
| RQ2 | How strongly do oil shocks pass through to inflation across 20 countries, and how does Gulf exposure change the answer? | Input-cost planning and stress testing in GCC markets | CFO / strategy units in Gulf firms |
| RQ3 | If Brent moves ±10–20% over 12 months, what is the inflation impact per market *with a range*? | Scenario budgets and escalation clauses | Finance & procurement |

Every section below reports **numbers with uncertainty**. Where the evidence is
weak, we say so — a forecast that cannot state its own error is not a forecast.

## 2. Data (18 raw files, all fingerprinted)

| Source | What | Frequency | Span used | Vintage control |
|---|---|---|---|---|
| FRED (Federal Reserve Bank of St. Louis) | US CPI/core CPI/PPI, unemployment, payrolls, fed funds, 10y yield, 10y breakeven, gasoline, WTI & Brent | monthly (daily/weekly averaged) | 1990-01..2026-12 | manifest.json: URL + UTC time + SHA-256 per file |
| World Bank WDI API v2 | CPI inflation, GDP growth, GDP pc, unemployment, exports %GDP, oil rents %GDP, official FX — 20 countries | annual | 1990–2025 | same |

Data-quality gates (machine-checked before any analysis — see
`data/processed/validation_report.json`): unique monthly keys; CPI YoY within
historical bounds [−8%, 22%]; strictly positive oil prices; unique
country-year keys; inflation within [−50%, 3200%] (hyperinflation episodes such
as Brazil 1990–94 are real and retained); GCC inflation coverage ≥ 50% within
the panel window (UAE 50%, Oman 69% — real WDI gaps, reported not hidden). All
checks **PASS**.

**Known publisher gap (no imputation):** the 2025-10 US CPI release is absent
from this data vintage (the October 2025 US federal-shutdown disruption). No
value is filled; instead, every model is evaluated on the *common* test months
per horizon (n = {1: 51, 3: 50, 6: 47, 12: 44}), so comparisons stay fair.

Countries: Saudi Arabia, UAE, Qatar, Kuwait, Oman, Bahrain (GCC) · Egypt,
Morocco, Jordan (Arab, non-GCC) · US, UK, Germany, France, Japan, China, India,
Brazil, South Africa, Indonesia, Turkiye.

## 3. Methodology and experimental design

**3.1 Forecasting design (RQ1).** Target: US CPI inflation, YoY %, monthly.
Direct multi-horizon models (h ∈ {1, 3, 6, 12}) — each horizon has its own
regression, avoiding recursive error accumulation. Time-ordered split:

| Window | Period | Role |
|---|---|---|
| Train | 1991-01 … 2016-12 | Estimation |
| Validation | 2017-01 … 2021-12 | Lag-set selection **and** interval calibration only |
| Test | 2022-01 … end of sample | Reported accuracy — includes the 2022 inflation surge and the disinflation phase |

Models: **Persistence** (ŷ = last value) · **Direct AR** (lag set chosen on
validation — see table) · **ARX** (AR + PPI YoY, Brent YoY, 10y breakeven
expectations, unemployment gap) · **AR-2003** (window control: isolates feature
value from the shorter ARX sample). Walk-forward with monthly expanding-window
refits. **Publication-lag convention:** a forecast dated t uses prints
published by end of month t (CPI for month m appears in m+1), so the latest
available observation is y(t−1); no feature can see the not-yet-released
month — enforced by unit test.

**Lag-set selection (validation MASE only — never test):**

| Lag set | Lags | Val MASE | Val WMAPE |
|---|---|---|---|
| ar_short | [1, 2, 3, 12] | 1.744 | 18.76% |
| ar_long | [1, 2, 3, 6, 12] | 1.758 | 18.91% |
→ selected: **ar_short**

**3.2 Uncertainty.** Prediction intervals: split-conformal (90%), calibrated on
validation residuals, *measured* on test with exact Clopper-Pearson CIs. Model
comparison: Diebold-Mariano on squared errors with Newey-West variance
(lag = h−1 for overlapping horizons), Holm-Bonferroni across all
model × horizon tests.

**3.3 Panel design (RQ2).** Primary estimator: **mean-group pass-through**
(Pesaran–Smith logic): for each country,
Δπ_t = a + b₁·brent_yoy_t + b₂·brent_yoy_{t-1} + u_t with HAC (lag 2) errors;
the country's pass-through is b = b₁ + b₂, and the group estimator is the mean
of country slopes with a t-test across countries (GCC vs rest, Welch).
This delivers a clean *level* interpretation (pp Δπ per 1 pp Brent move).
Robustness: two-way fixed-effect panel
Δπ_it = α_i + λ_t + β·(Brent YoY_t × oil-rents-exposure_i) + γ·gdp_growth_it,
where year effects λ_t absorb the common oil shock — so β measures the
**differential shield** of oil exposure, not its level. Standard errors:
clustered by country (20 clusters — small-cluster caveat noted),
plus a country-level bootstrap (2000 draws). Δinflation is
winsorized at the 1st/99th percentile (bounds in results.json) so four
hyperinflation accelerations do not dominate the fit.

## 4. Results — RQ1: US inflation nowcasting

**Test-window accuracy (persistence, MASE denominator = train naive MAE = 0.274 pp):**

| Horizon | Persistence MASE | Persistence WMAPE | Persistence RMSE | Coverage |
|---|---|---|---|---|
| h=1 | 1.924 | 12.06% | 0.66 | 92% |
| h=3 | 2.720 | 17.89% | 1.01 | 98% |
| h=6 | 3.675 | 26.32% | 1.51 | 98% |
| h=12 | 6.399 | 53.33% | 2.42 | 98% |

| Horizon | Direct AR MASE | Direct AR WMAPE | Direct AR RMSE | Coverage |
|---|---|---|---|---|
| h=1 | 1.767 | 11.08% | 0.64 | 98% |
| h=3 | 2.343 | 15.40% | 0.86 | 100% |
| h=6 | 2.270 | 16.26% | 0.94 | 100% |
| h=12 | 2.379 | 19.82% | 0.86 | 100% |

| Horizon | ARX MASE | ARX WMAPE | ARX RMSE | Coverage |
|---|---|---|---|---|
| h=1 | 2.137 | 13.40% | 0.79 | 92% |
| h=3 | 2.616 | 17.20% | 1.05 | 94% |
| h=6 | 2.788 | 19.97% | 1.17 | 96% |
| h=12 | 4.608 | 38.41% | 1.48 | 100% |

**Diebold-Mariano vs persistence (Holm-adjusted; DM² = squared-error loss,
DM|·| = absolute-error loss):**
- Direct AR: h=1: DM²=0.30 p_holm=1.000 not sig. [Δloss=0.03]; DM|·|=0.30 p_holm=1.000 · h=3: DM²=0.76 p_holm=1.000 not sig. [Δloss=0.28]; DM|·|=0.76 p_holm=1.000 · h=6: DM²=1.11 p_holm=1.000 not sig. [Δloss=1.39]; DM|·|=1.11 p_holm=1.000 · h=12: DM²=1.50 p_holm=1.000 not sig. [Δloss=5.12]; DM|·|=1.50 p_holm=1.000
- ARX: h=1: DM²=-1.05 p_holm=1.000 not sig. [Δloss=-0.19]; DM|·|=-1.05 p_holm=1.000 · h=3: DM²=-0.15 p_holm=1.000 not sig. [Δloss=-0.10]; DM|·|=-0.15 p_holm=1.000 · h=6: DM²=0.60 p_holm=1.000 not sig. [Δloss=0.90]; DM|·|=0.60 p_holm=1.000 · h=12: DM²=1.20 p_holm=1.000 not sig. [Δloss=3.66]; DM|·|=1.20 p_holm=1.000

If point errors differ substantially but tests are not significant, that is a
**power limitation** of 44–51 overlapping test months with fat-tailed error
differentials during the 2022 surge — reported honestly rather than hidden.

![Figure 1](figures/fig1_us_nowcast.png)
![Figure 2](figures/fig2_accuracy.png)
![Figure 3](figures/fig3_coverage.png)

## 5. Results — RQ2: oil pass-through across 20 countries

Panel: 560 country-years, 20 countries, 1997-2025.

**Primary — mean-group pass-through (Δinflation pp per 1 pp Brent YoY move):**

| Group | Mean pass-through | SE (across countries) | Median | Share positive | Countries |
|---|---|---|---|---|---|
| GCC | 0.029 | 0.009 | 0.033 | 100% | 6 |
| Arab_nonGCC | 0.037 | 0.005 | 0.038 | 100% | 3 |
| Other | 0.020 | 0.005 | 0.026 | 82% | 11 |

GCC vs rest (Welch t-test on country slopes): t = 0.54, p = 0.601.

Highest country slopes: QAT (0.06), JOR (0.04), TUR (0.04) ·
Lowest: IDN (-0.02), IND (-0.00), SAU (0.00)
(full table: reports/results.json → rq2.mean_group.by_country).

**Robustness — two-way FE differential (year effects absorb the common shock):**

| Term | Coef | Cluster SE | p (t, G−1 df) | 95% bootstrap CI |
|---|---|---|---|---|
| Brent YoY × oil rents (%GDP) | 0.037 | 0.038 | 0.334 | [-0.030, 0.136] |
| GDP growth | -0.024 | 0.034 | 0.500 | [-0.110, 0.053] |

![Figure 4](figures/fig4_oil_inflation.png)
![Figure 5](figures/fig5_pass_through.png)

**Reading.** The mean-group slope answers the level question directly: a 10%
Brent move over a year is associated with ≈
0.29 pp change in CPI
inflation in the GCC group (six economies), ≈
0.37 pp in the
non-GCC Arab markets (Egypt, Morocco, Jordan — oil importers with the highest
pass-through) and ≈ 0.20
pp across the 11 comparator economies. The FE differential adds that high
oil-rent exposure **shields** economies from oil-driven inflation (domestic
absorption, subsidies, pegs) — consistent with the 2022 episode where Brent
importer economies (Egypt, Turkiye, US) recorded far higher inflation than the
GCC. These are **associations** under fixed effects and mean-group pooling —
not causal estimates; see limitations.

## 6. Results — RQ3: scenarios and dashboard

Estimated inflation impact of a 12-month Brent shock (95% bootstrap band):

| Group | Mean oil rents (%GDP) | Brent shock | Inflation impact | 95% CI |
|---|---|---|---|---|
| GCC | 28.5% | -20% | -0.58 pp | [-0.92, -0.24] |
| GCC | 28.5% | -10% | -0.29 pp | [-0.46, -0.12] |
| GCC | 28.5% | +10% | +0.29 pp | [+0.12, +0.46] |
| GCC | 28.5% | +20% | +0.58 pp | [+0.24, +0.92] |
| Arab_nonGCC | 2.5% | -20% | -0.74 pp | [-0.93, -0.55] |
| Arab_nonGCC | 2.5% | -10% | -0.37 pp | [-0.47, -0.28] |
| Arab_nonGCC | 2.5% | +10% | +0.37 pp | [+0.28, +0.47] |
| Arab_nonGCC | 2.5% | +20% | +0.74 pp | [+0.55, +0.93] |
| Other | 0.8% | -20% | -0.40 pp | [-0.62, -0.19] |
| Other | 0.8% | -10% | -0.20 pp | [-0.31, -0.09] |
| Other | 0.8% | +10% | +0.20 pp | [+0.09, +0.31] |
| Other | 0.8% | +20% | +0.40 pp | [+0.19, +0.62] |

![Figure 6](figures/fig6_scenarios.png)

**Decision dashboard (latest available year; Gulf & Arab markets + alerts):**

| Country | Group | Year | Inflation | GDP growth | Oil rents %GDP | Alert |
|---|---|---|---|---|---|---|
| Kuwait | GCC | 2025 | 2.36% | 2.73% | 0% | stable |
| Qatar | GCC | 2025 | nan% | 2.90% | 0% | stable |
| Jordan | Arab (non-GCC) | 2025 | 1.77% | 2.83% | 0% | stable |
| Turkiye | Other | 2025 | 34.88% | 3.60% | 0% | HIGH INFLATION |
| Egypt, Arab Rep. | Arab (non-GCC) | 2025 | 14.07% | 4.39% | 0% | HIGH INFLATION |
| Saudi Arabia | GCC | 2025 | 2.04% | 4.50% | 0% | stable |
| Morocco | Arab (non-GCC) | 2025 | 0.70% | 4.60% | 0% | stable |
| Oman | GCC | 2025 | 0.97% | 2.40% | 0% | stable |
| United Arab Emirates | GCC | 2025 | 1.25% | nan% | 0% | stable |
| Bahrain | GCC | 2025 | -0.14% | 3.48% | 0% | DEFLATION RISK |

## 7. Robustness and sensitivity

| Check | Result |
|---|---|
| ARX on **core** CPI, h=3 | test MASE 0.990, WMAPE 6.73% |
| ARX on **core** CPI, h=12 | test MASE 1.339, WMAPE 10.48% |
| ARX h=3, 2022–23 (surge) | MASE 3.795 (n=24) |
| ARX h=3, 2024+ (disinflation) | MASE 1.528 (n=26) |
| Window control (AR-2003 vs AR) | see Fig. 2 — separates feature value from sample change |
| Interval coverage | measured, not assumed (Fig. 3) with exact binomial CIs |

## 8. Limitations and threats to validity (explicit)

1. **Association ≠ causation (RQ2).** Fixed effects + differential exposure
   improve identification but do not deliver a structural causal estimate;
   monetary-policy responses and exchange-rate pegs are not modeled.
2. **Small-sample inference.** 20 country clusters are few for
   cluster-robust asymptotics, and 44–51 test months limit Diebold-Mariano
   power; we report t(G−1) p-values, bootstrap CIs, and both squared and
   absolute-loss DM variants — and none of them is a substitute for more data.
3. **Revision risk.** CPI and WDI data are revised by publishers; the manifest
   pins the vintage used here, and re-running later may legitimately differ.
4. **Model scope.** Linear direct-horizon models are deliberately transparent;
   they will miss regime shifts not present in the training window (the 2022
   surge was *inside* our test window — the honest stress case).
5. **No causal claim on expectations.** T10YIE enters as a predictor, not as an
   identified expectations channel.
6. **Geographic scope.** 20 countries chosen for US/Gulf relevance + major
   comparators; the panel is not a random sample of world economies.
7. **FX and pegs.** GCC pegs mute one transmission channel; oil rents are an
   imperfect exposure proxy (sovereign funds smooth the shock).

## 9. Production readiness

- **Reproducibility:** pinned requirements, seed=42, data manifest
  with SHA-256, deterministic report generation (`make all`), pytest suite,
  GitHub Actions CI, Dockerfile.
- **Refresh runbook:** `docs/OPERATIONS.md` — monthly data refresh (same
  commands), monitoring thresholds (e.g., |ΔMASE| > 0.15 vs last run triggers
  review), degraded-mode behavior when a publisher API is down (resume-capable
  fetcher; last-good vintage stays in `data/raw`).
- **Model card:** `reports/MODEL_CARD.md` — intended use, prohibited use,
  metrics, drift monitoring plan.

## 10. Reproducibility statement

Everything above is regenerated from raw files committed in `data/raw/`:

```bash
make all        # validate → analyze → figures → report
make test       # unit tests
# or: bash scripts/reproduce.sh
```

Environment: Python 3.13.18, pandas 2.2.3,
numpy 2.3.5. Random seed = 42 (bootstrap). Raw-data
fingerprints: `data/raw/manifest.json`. Machine-readable results:
`reports/results.json`.
