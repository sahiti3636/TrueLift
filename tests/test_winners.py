import numpy as np
import pandas as pd
import pytest

from src.winners.shrinkage import expected_overstatement, fit_tau, shrink
from src.winners.validate import half_split, repeated_splits


def shared_control_covariance(k, arm_sd=0.05, control_sd=0.03):
    names = [f"arm{i}" for i in range(k)]
    return pd.DataFrame(control_sd**2 + arm_sd**2 * np.eye(k), index=names, columns=names)


def test_diagonal_case_matches_textbook_formula():
    rng = np.random.default_rng(0)
    variances = rng.uniform(0.001, 0.01, 40)
    estimate = pd.Series(0.1 + rng.normal(0, 0.08, 40) + rng.normal(0, np.sqrt(variances)))
    result = shrink(estimate, pd.DataFrame(np.diag(variances)))
    expected = result.mu + result.tau**2 / (result.tau**2 + variances) * (estimate - result.mu)
    np.testing.assert_allclose(result.mean, expected)
    assert result.tau_interval[0] < result.tau < result.tau_interval[1]


def test_recovers_mu_and_tau_and_calibrates():
    rng = np.random.default_rng(1)
    v = shared_control_covariance(53)
    factor = np.linalg.cholesky(v)
    taus, covered, bias_raw, bias_shrunk = [], [], [], []
    for _ in range(400):
        theta = rng.normal(0.13, 0.06, 53)
        estimate = pd.Series(theta + factor @ rng.standard_normal(53), index=v.index)
        result = shrink(estimate, v, interval=False)
        taus.append(result.tau)
        covered.append((np.abs(theta - result.mean) < 1.96 * result.sd).mean())
        top = int(np.argmax(estimate))
        bias_raw.append(estimate.iloc[top] - theta[top])
        bias_shrunk.append(result.mean.iloc[top] - theta[top])
    assert np.mean(taus) == pytest.approx(0.06, rel=0.1)
    assert np.mean(covered) == pytest.approx(0.95, abs=0.02)
    assert np.mean(bias_raw) > 0.04
    assert abs(np.mean(bias_shrunk)) < 0.012
    predicted = expected_overstatement(0.13, 0.06, v, 20_000, seed=2)["mean_overstatement"]
    assert predicted == pytest.approx(np.mean(bias_raw), abs=0.01)


def test_tau_is_zero_when_effects_are_identical():
    v = shared_control_covariance(30)
    estimate = np.full(30, 0.2)
    assert fit_tau(estimate, v.to_numpy()) == 0
    result = shrink(pd.Series(estimate, index=v.index), v)
    assert result.mean.to_numpy() == pytest.approx(np.full(30, 0.2))


def test_half_split_balances_every_cell():
    cell = np.repeat(np.arange(500), np.random.default_rng(0).integers(1, 8, 500))
    side = half_split(cell, np.random.default_rng(1))
    sizes, first = np.bincount(cell), np.bincount(cell, side)
    assert np.abs(first - sizes / 2).max() <= 0.5
    singles = sizes == 1
    assert 0.2 < first[singles].mean() < 0.8


def test_split_check_finds_overstatement_when_all_arms_are_equal():
    rng = np.random.default_rng(3)
    n = 4000
    arm = rng.choice(["control"] + [f"a{i}" for i in range(12)], n)
    x = rng.normal(size=(n, 1))
    y = x[:, 0] + 0.2 * (arm != "control") + rng.normal(size=n)
    result = repeated_splits(y, arm, np.zeros(n, int), x, "control", n_splits=40, seed=0)
    assert (result["raw"] - result["check"]).mean() > 0.1
    assert (result["shrunk"] - result["check"]).mean() < 0.6 * (result["raw"] - result["check"]).mean()
    assert result["mse_shrunk"].mean() < result["mse_raw"].mean()
