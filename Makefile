PY ?= .venv/bin/python

.PHONY: setup data audit replicate test all

setup:
	python3.12 -m venv .venv
	$(PY) -m pip install -r requirements.txt

data:
	$(PY) -m src.data.download
	$(PY) -m src.data.load

audit:
	$(PY) -m src.data.checks

replicate:
	$(PY) -m src.effects.replicate

test:
	$(PY) -m pytest -q

# Later phases add their targets here.
all: data audit replicate
