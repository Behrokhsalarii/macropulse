# MacroPulse — build entrypoints. Everything is offline after `make data`.
.PHONY: all data prepare analyze report test clean

export PYTHONPATH := src
export MPLCONFIGDIR := .mplconfig

all: data prepare analyze test
	@echo "=== MacroPulse pipeline complete ==="

data:
	python -m macropulse.data_fetch

prepare:
	python -m macropulse.data_prepare

analyze:
	python -m macropulse.run_all

report: analyze
	@echo "report: reports/FINAL_REPORT.md | results: reports/results.json"

test:
	python -m pytest tests/ -q

clean:
	rm -rf data/processed/*.csv reports/figures/*.png reports/results.json \
	       reports/FINAL_REPORT.md .mplconfig
