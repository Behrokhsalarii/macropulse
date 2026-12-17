#!/usr/bin/env bash
# MacroPulse — one-shot reproduction.
# Offline by default (raw data is committed). Use `./scripts/reproduce.sh --fetch`
# to refresh from the publishers first.
set -euo pipefail
cd "$(dirname "$0")/.."

export PYTHONPATH=src
export MPLCONFIGDIR="${MPLCONFIGDIR:-.mplconfig}"

if [[ "${1:-}" == "--fetch" ]]; then
  echo "[1/4] fetching real data (resumable) ..."
  python -m macropulse.data_fetch
else
  echo "[1/4] using committed raw data (offline mode; pass --fetch to refresh)"
fi

echo "[2/4] preparing validated panels ..."
python -m macropulse.data_prepare

echo "[3/4] running analysis (backtest, panel econometrics, scenarios) ..."
python -m macropulse.run_all

echo "[4/4] unit tests ..."
python -m pytest tests/ -q

echo "DONE — see reports/FINAL_REPORT.md and reports/results.json"
