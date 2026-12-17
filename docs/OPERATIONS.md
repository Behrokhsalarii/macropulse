# Operations Runbook — MacroPulse

## Refresh cadence
| Data | Publisher rhythm | Action |
|---|---|---|
| FRED monthly series (CPI ~mid-month, labor first Friday, PPI mid-month) | monthly | `make data && make all` after each release |
| Oil prices (daily) | daily | no action — monthly means are computed at analysis time |
| World Bank WDI | quarterly-ish (`lastupdated` in API metadata) | `make data && make all` on each WDI update |

## Standard refresh procedure
```bash
make data     # resumable; keeps last-good files on any failure
make all      # validation gates → analysis → figures → report
make test     # must be green before sharing results
```
Checklist after every refresh:
1. `data/raw/manifest.json` — did any SHA-256 change for a file you did not
   expect? A changed hash = a publisher revision → treat as new vintage and
   note it in the release notes.
2. `data/processed/validation_report.json` — all gates PASS?
3. `reports/results.json` — compare against the thresholds below.
4. Read the regenerated `reports/FINAL_REPORT.md` §7 (robustness) before any
   external circulation.

## Monitoring thresholds (alert → human review)
| Signal | Threshold | Why |
|---|---|---|
| Any model's test MASE | moves > 0.15 vs previous run | regime shift or data change |
| Conformal coverage (any horizon) | outside [85%, 100%] | intervals losing calibration |
| Validation gates | any FAIL | contract violation — stop downstream use |
| Mean-group pass-through (any group) | sign flip or > 50% magnitude change | structural break suspicion |
| Missing files after `make data` | > 0 | publisher/API issue — see degraded mode |

## Degraded modes (already implemented — know them, don't rebuild them)
| Failure | Behavior | What you do |
|---|---|---|
| Publisher API down / timeouts | fetcher retries with capped backoff, then **resumes** on next run; last-good files remain in `data/raw/` | re-run `make data` later; pipeline runs offline on committed data meanwhile |
| WDI bulk export 502 (happened for CPI index level at v1.0 vintage) | automatic fallback to per-country item API; ≥80% coverage accepted; gaps recorded in manifest `_missing_*` keys | read the manifest note; extend the fallback only if the indicator becomes analytically necessary |
| Missing release (e.g., US CPI 2025-10 shutdown gap) | **no imputation**; evaluation aligns on common months | nothing — this is the intended behavior |
| Unit tests fail after a library upgrade | CI blocks merge | pin the working versions in requirements.txt (exact pins are the norm here) |

## Incident playbook (data-quality incident)
1. **Freeze**: stop sharing outputs derived from the suspect run.
2. **Identify**: diff `data/raw/manifest.json` hashes vs the last known-good.
3. **Assess**: which results.json fields moved beyond monitoring thresholds?
4. **Decide**: publisher revision (document, re-release) vs pipeline bug
   (fix, add a regression test in tests/test_core.py).
5. **Record**: add a dated note to this file and the release notes.

## Ownership
| Area | Owner role |
|---|---|
| Data pipeline & gates | Data engineer |
| Models & evaluation | Quant/analytics lead |
| Report & external comms | Project lead (human review mandatory) |
| Publisher relations/terms | Compliance |
