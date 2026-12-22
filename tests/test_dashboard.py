"""The dashboard must show exactly what results/ holds: same arms, same numbers, nothing invented."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from src import dashboard

RESULTS = Path(__file__).resolve().parents[1] / "results"
pytestmark = pytest.mark.skipif(not (RESULTS / "effects.csv").exists(), reason="results/ not generated yet")


@pytest.fixture(scope="module")
def data():
    return dashboard.build()


def test_export_is_strict_json(data):
    json.dumps(data, allow_nan=False)  # raises on NaN or infinity


def test_every_arm_and_estimate_matches_effects_csv(data):
    effects = pd.read_csv(RESULTS / "effects.csv")
    for method in dashboard.METHODS:
        expected = effects[effects["method"] == method].set_index("arm")
        shown = {r["arm"]: r for r in data["effects"][method]}
        assert set(shown) == set(expected.index)
        assert len(shown) == 53
        for arm, row in shown.items():
            assert math.isclose(row["est"], expected.loc[arm, "estimate"], abs_tol=1e-5)
            assert math.isclose(row["lo"], expected.loc[arm, "ci_low"], abs_tol=1e-5)
            assert math.isclose(row["bh"], expected.loc[arm, "p_bh"], abs_tol=1e-5)


def test_headline_numbers_match_summaries(data):
    effects = json.loads((RESULTS / "effects_summary.json").read_text())
    winners = json.loads((RESULTS / "winners_summary.json").read_text())
    policy = json.loads((RESULTS / "policy_summary.json").read_text())
    assert data["method_summary"]["regression"]["significant_bh"] == effects["methods"]["regression"]["significant_bh"]
    assert math.isclose(data["winners"]["main"]["winner_shrunk_lift"], winners["main"]["winner_shrunk_lift"], abs_tol=1e-5)
    main = policy["main_comparison_personalised_minus_best_single"]
    assert math.isclose(data["policy"]["summary"]["main"]["estimate"], main["estimate"], abs_tol=1e-5)


def test_splits_reproduce_reported_overstatement(data):
    """The histogram is binned in the browser from these rows; their mean must equal the reported one."""
    rows = data["splits"]
    raw = sum(r[1] - r[3] for r in rows) / len(rows)
    shrunk = sum(r[2] - r[3] for r in rows) / len(rows)
    assert len(rows) == data["split_summary"]["splits"]
    assert math.isclose(raw, data["split_summary"]["overstatement_raw"]["mean"], abs_tol=1e-4)
    assert math.isclose(shrunk, data["split_summary"]["overstatement_shrunk"]["mean"], abs_tol=1e-4)


def test_written_file_matches_build(tmp_path, monkeypatch, data):
    out = tmp_path / "data.js"
    monkeypatch.setattr(dashboard, "OUT", out)
    dashboard.main()
    text = out.read_text()
    payload = text[text.index("=") + 1:].strip().rstrip(";")
    assert json.loads(payload) == json.loads(json.dumps(data))
