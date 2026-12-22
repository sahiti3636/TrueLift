import numpy as np
import pandas as pd
import pytest

from src.hte.evaluate import blp, gates, rank_groups, rate
from src.hte.models import (cv_gain_over_constant, fit_dr_learner, pseudo_outcome, stratified_folds,
                            with_constant_fallback)

GRID = {"learning_rate": 0.05, "num_leaves": [4], "min_child_samples": [50], "n_estimators": [100, 300]}


def simulate(n, rng, slope=0.5):
    """Chance of treatment and baseline both vary by cohort, as in the megastudy."""
    cohort = rng.integers(0, 6, n)
    e = np.array([0.2, 0.5, 0.8, 0.3, 0.6, 0.9])[cohort]
    x = np.column_stack([rng.normal(size=n), rng.normal(size=n), cohort])
    d = (rng.random(n) < e).astype(int)
    tau = 0.3 + slope * x[:, 0]
    y = 1 + 0.5 * cohort + x[:, 1] + d * tau + rng.normal(size=n)
    return x, y, d, e, cohort, tau


def test_folds_are_balanced_within_cells():
    cell = np.repeat(np.arange(7), [3, 10, 11, 25, 1, 5, 40])
    fold = stratified_folds(cell, 5, seed=0)
    for c in np.unique(cell):
        counts = np.bincount(fold[cell == c], minlength=5)
        assert counts.max() - counts.min() <= 1


def test_pseudo_outcome_is_unbiased_with_wrong_outcome_models():
    rng = np.random.default_rng(0)
    x, y, d, e, _, tau = simulate(400_000, rng)
    wrong = np.zeros(len(y))
    assert pseudo_outcome(y, d, e, wrong, wrong).mean() == pytest.approx(tau.mean(), abs=0.02)


def test_dr_learner_recovers_heterogeneity():
    rng = np.random.default_rng(1)
    x, y, d, e, cohort, tau = simulate(20_000, rng)
    model = fit_dr_learner(x, y, d, e, stratified_folds(cohort * 2 + d, 5, 1), GRID, seed=1)
    x_new, *_, tau_new = simulate(5_000, rng)
    assert np.corrcoef(model.effect(x_new), tau_new)[0, 1] > 0.8
    assert np.corrcoef(model.t_effect(x_new), tau_new)[0, 1] > 0.8


@pytest.mark.parametrize("slope, falls_back", [(0.0, True), (0.5, False)])
def test_constant_fallback_only_without_heterogeneity(slope, falls_back):
    """No true heterogeneity: CV cannot beat a constant, so the fallback predicts the average for everyone."""
    rng = np.random.default_rng(3)
    x, y, d, e, cohort, tau = simulate(8_000, rng, slope=slope)
    model = fit_dr_learner(x, y, d, e, stratified_folds(cohort * 2 + d, 5, 3), GRID, seed=3)
    assert (cv_gain_over_constant(model) <= 0) == falls_back
    fallback = with_constant_fallback(model)
    x_new = simulate(1_000, rng, slope=slope)[0]
    if falls_back:
        assert np.all(fallback.effect(x_new) == model.effect_mean)
        assert model.effect_mean == pytest.approx(0.3, abs=0.1)
    else:
        assert np.array_equal(fallback.effect(x_new), model.effect(x_new))


@pytest.mark.parametrize("slope", [0.0, 0.5])
def test_blp_and_gates_with_true_effect(slope):
    rng = np.random.default_rng(2)
    x, y, d, e, cohort, tau = simulate(40_000, rng, slope=slope)
    baseline = 1 + 0.5 * cohort + x[:, 1]
    score = tau if slope else x[:, 0]
    result = blp(y, d, e, cohort, baseline, score)
    assert result["ate"] == pytest.approx(0.3, abs=4 * result["ate_se"])
    expected_slope = 1.0 if slope else 0.0
    assert result["slope"] == pytest.approx(expected_slope, abs=4 * result["slope_se"])
    table, gap = gates(y, d, e, cohort, baseline, score, 5, seed=0)
    group = rank_groups(score, 5, 0)
    truth = [tau[group == g].mean() for g in range(5)]
    assert np.all(np.abs(table["estimate"] - truth) < 4 * table["se"])


def test_blp_false_positive_rate():
    rng = np.random.default_rng(3)
    p = []
    for _ in range(300):
        x, y, d, e, cohort, _ = simulate(2_000, rng, slope=0.0)
        p.append(blp(y, d, e, cohort, x[:, 1], rng.normal(size=len(y)))["slope_p"])
    assert np.mean(np.array(p) < 0.05) == pytest.approx(0.05, abs=0.035)


def test_rate_is_centred_under_null_and_positive_under_heterogeneity():
    rng = np.random.default_rng(4)
    n = 20_000
    cell = rng.integers(0, 10, n)
    signal = rng.normal(size=n)
    noise = rng.normal(scale=3, size=n)
    null, _ = rate(0.3 + noise, signal, cell, draws=300, seed=0)
    real, toc = rate(0.3 + signal + noise, signal, cell, draws=300, seed=0)
    assert abs(null["autoc"]) < 3 * null["autoc_se"]
    assert real["autoc"] > 4 * real["autoc_se"]
    assert toc["toc"].iloc[-1] == pytest.approx(0, abs=1e-9)
    assert null["autoc_se"] == pytest.approx(real["autoc_se"], rel=0.25)
