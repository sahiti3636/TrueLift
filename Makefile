PY ?= .venv/bin/python

.PHONY: setup data audit replicate split design effects winners hte policy longterm notebooks dashboard serve test all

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

split:
	$(PY) -m src.data.split

design:
	$(PY) -m src.effects.design

effects:
	$(PY) -m src.effects.estimate
	$(PY) -m src.effects.ranking_check

winners:
	$(PY) -m src.winners.analyse

hte:
	$(PY) -m src.hte.analyse

policy:
	$(PY) -m src.policy.analyse

longterm:
	$(PY) -m src.longterm.analyse

notebooks:
	$(PY) -m src.notebooks

dashboard:
	$(PY) -m src.dashboard

serve:
	$(PY) -m http.server 8000 --directory dashboard

test:
	$(PY) -m pytest -q

all: data audit replicate split design effects winners hte policy longterm notebooks dashboard
