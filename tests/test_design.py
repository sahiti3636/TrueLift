import numpy as np
import pandas as pd
import pytest

from src.config import ROOT, load_config
from src.data.split import fingerprint, make_split
from src.effects.design import contrast_se, residual_variance


def fake_people(seed=0, n=3001):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "participant_id": [f"p{i:05d}" for i in range(n)],
        "cohort": rng.choice(["x", "y"], n), "arm": rng.choice(["a", "b", "c"], n, p=[0.7, 0.29, 0.01]),
    })


def test_split_is_balanced_in_every_cell():
    people = fake_people()
    split = make_split(people, 0.5, seed=1)
    assert split.index.is_unique and len(split) == len(people)
    side = people["participant_id"].map(split).eq("evaluation")
    cells = side.groupby([people["cohort"], people["arm"]]).agg(["sum", "size"])
    assert (cells["sum"] - cells["size"] / 2).abs().max() <= 0.5


def test_split_ignores_row_order_but_depends_on_seed():
    people = fake_people()
    original = fingerprint(make_split(people, 0.5, seed=1))
    assert fingerprint(make_split(people.sample(frac=1, random_state=0), 0.5, seed=1)) == original
    assert fingerprint(make_split(people, 0.5, seed=2)) != original


def test_single_person_cells_land_on_both_sides():
    people = pd.DataFrame({"participant_id": [f"p{i}" for i in range(400)],
                           "cohort": [f"c{i}" for i in range(400)], "arm": "a"})
    assert make_split(people, 0.5, seed=3).eq("evaluation").mean() == pytest.approx(0.5, abs=0.1)


def test_contrast_se_single_cohort():
    se = contrast_se(pd.Series({1: 50}), pd.Series({1: 200}), pd.Series({1: 7.0}), variance=4.0)
    assert se == pytest.approx(np.sqrt(4 / 50 + 4 / 200))


def test_residual_variance_removes_cohort_and_covariate():
    rng = np.random.default_rng(0)
    cohort = pd.Series(rng.integers(0, 5, 20_000))
    x = pd.DataFrame({"x": rng.normal(size=20_000)})
    y = 3 * cohort + 2 * x["x"] + rng.normal(size=20_000)
    assert residual_variance(y, x, cohort) == pytest.approx(1, rel=0.05)
    assert residual_variance(y, x[[]], cohort) == pytest.approx(5, rel=0.05)


def test_every_arm_has_a_cost():
    costs = pd.read_csv(ROOT / "configs" / "arm_costs.csv").set_index("arm")
    arms = pd.read_csv(ROOT / "configs" / "assignment_probabilities.csv")["arm"]
    assert set(costs.index) == set(arms)
    assert (costs["low_per_visit"] <= costs["high_per_visit"]).all()
    assert set(load_config()["hte"]["excluded_arms"]) <= set(arms)
