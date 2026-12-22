import numpy as np
import pandas as pd
import pytest

from src.effects.fixed_effects import authors_weight, fit


def simulate(n_people, seed, effects=(0.5, -0.3), confounded=False):
    """Two cohorts with different arm odds, uneven histories and a treatment effect in weeks 1-2."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_people):
        cohort = "x" if i % 2 else "y"
        arm = rng.choice(["control", "a", "b"], p=[0.2, 0.7, 0.1] if cohort == "x" else [0.4, 0.2, 0.4])
        person = rng.normal()
        shift = 2.0 if confounded and cohort == "x" else 0.0
        for week in [w for w in range(-int(rng.integers(2, 7)), 5) if w != 0]:
            effect = {"control": 0, "a": effects[0], "b": effects[1]}[arm] if 1 <= week <= 2 else 0
            y = person + 0.1 * week + shift * (week > 0) + effect + rng.normal()
            rows.append((f"p{i}", week, arm, cohort, 3.0 if cohort == "x" else 1.0, y))
    return pd.DataFrame(rows, columns=["participant_id", "week", "arm", "cohort", "cohort_length", "y"])


def test_matches_brute_force_dummy_regression():
    rows = simulate(60, seed=3)
    periods = {"during": (1, 2), "post": (3, 4)}
    result = fit(rows, "y", periods, "control")

    columns = [(rows["arm"].eq(arm) & rows["week"].between(*span)).to_numpy(float)
               for span in periods.values() for arm in ["a", "b"]]
    people = pd.get_dummies(rows["participant_id"]).to_numpy(float)
    # Person dummies span each cohort's week dummies, so drop one week per cohort. The design then has full
    # rank and an exact inverse; pinv on the rank-deficient version depends on how NumPy treats tiny singular values.
    labels = rows["cohort"].astype(str) + "_" + rows["week"].astype(str)
    weeks = pd.get_dummies(labels).drop(columns=labels.groupby(rows["cohort"]).first().to_numpy()).to_numpy(float)
    x = np.column_stack([*columns, people, weeks])
    assert np.linalg.matrix_rank(x) == x.shape[1]
    y, w = rows["y"].to_numpy(), authors_weight(rows).to_numpy()
    bread = np.linalg.inv(x.T @ (w[:, None] * x))
    beta = bread @ x.T @ (w * y)
    scores = pd.DataFrame(x * (w * (y - x @ beta))[:, None]).groupby(rows["participant_id"]).sum().to_numpy()
    sandwich = bread @ scores.T @ scores @ bread
    n, g = len(rows), rows["participant_id"].nunique()
    n_week_effects = weeks.shape[1]  # one already dropped per cohort
    factor = g / (g - 1) * (n - 1) / (n - 4 - n_week_effects)

    np.testing.assert_allclose(result.estimate, beta[:4], atol=1e-8)
    np.testing.assert_allclose(result.se, np.sqrt(factor * np.diag(sandwich)[:4]), rtol=1e-6)


def test_recovers_known_effects_when_cohorts_confound():
    result = fit(simulate(4000, seed=4, confounded=True), "y", {"during": (1, 2)}, "control")
    z = (result.estimate["during"] - pd.Series({"a": 0.5, "b": -0.3})) / result.se["during"]
    assert z.abs().max() < 4
    assert result.se.max() < 0.12


def test_weights_balance_arms_and_scale_with_cohort_length():
    rows = simulate(200, seed=5)
    totals = rows.assign(w=authors_weight(rows)).groupby(["cohort", "arm"])["w"].sum()
    assert totals["x"].to_numpy() == pytest.approx([3, 3, 3])
    assert totals["y"].to_numpy() == pytest.approx([1, 1, 1])


def test_wald_test_detects_effects():
    rows = simulate(2000, seed=6)
    result = fit(rows, "y", {"during": (1, 2)}, "control")
    assert result.wald("during", equal_only=False)[2] < 1e-6
    assert result.wald("during", equal_only=True)[1] == 1
