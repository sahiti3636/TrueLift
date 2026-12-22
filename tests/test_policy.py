import numpy as np
import pytest

from src.policy.evaluate import bootstrap_means, contributions, per_person
from src.policy.learn import mixed, personalised, predicted_spend, uniform_within_budget, within_budget


def simulate(n, rng):
    """Three options; assignment odds and baseline vary by cohort; option 2 helps only when x > 0."""
    cohort = rng.integers(0, 4, n)
    odds = np.array([[0.2, 0.4, 0.4], [0.5, 0.25, 0.25], [0.1, 0.6, 0.3], [0.3, 0.1, 0.6]])
    p = odds[cohort]
    received = (rng.random(n)[:, None] > np.cumsum(p, axis=1)).sum(axis=1)
    x = rng.normal(size=n)
    truth = np.column_stack([1 + 0.5 * cohort, 1.2 + 0.5 * cohort, 1 + 0.5 * cohort + 0.6 * (x > 0)])
    y = truth[np.arange(n), received] + rng.normal(size=n)
    return x, y, received, p, truth, cohort


@pytest.mark.parametrize("use_model", [False, True])
def test_policy_value_is_unbiased_even_with_a_wrong_model(use_model):
    rng = np.random.default_rng(0)
    values = []
    for _ in range(200):
        x, y, received, p, truth, _ = simulate(5_000, rng)
        policy = np.zeros_like(p)
        policy[np.arange(len(x)), np.where(x > 0, 2, 1)] = 1
        wrong = np.full_like(p, 2.0) if use_model else None
        values.append(per_person(policy, contributions(y, received, p, wrong)).mean())
    # Half get option 2 (1.6 + 0.5 cohort), half option 1 (1.2 + 0.5 cohort); mean cohort is 1.5
    assert np.mean(values) == pytest.approx(0.5 * 1.6 + 0.5 * 1.2 + 0.5 * 1.5, abs=0.02)


def test_good_model_reduces_noise():
    rng = np.random.default_rng(1)
    ipw, dr = [], []
    for _ in range(200):
        x, y, received, p, truth, _ = simulate(3_000, rng)
        policy = personalised(np.column_stack([np.zeros(len(x)), np.full(len(x), 0.2), 0.6 * (x > 0)]))
        ipw.append(per_person(policy, contributions(y, received, p)).mean())
        dr.append(per_person(policy, contributions(y, received, p, truth)).mean())
    assert np.std(dr) < 0.6 * np.std(ipw)


def test_other_arms_and_impossible_options():
    y = np.array([1.0, 2.0, 3.0])
    p = np.array([[0.5, 0.5], [0.5, 0.5], [0.5, 0.0]])
    g = contributions(y, np.array([0, -1, 0]), p, np.ones((3, 2)))
    np.testing.assert_allclose(g, [[1.0, 1.0], [1.0, 1.0], [5.0, 1.0]])
    with pytest.raises(ValueError):
        contributions(y, np.array([0, 1, 1]), p)


def test_budget_policy_fits_budget_and_spends_more_when_allowed():
    rng = np.random.default_rng(2)
    effect = np.column_stack([np.zeros(1000), rng.normal(0.3, 0.1, 1000), rng.normal(0.2, 0.1, 1000)])
    cost = np.column_stack([np.zeros(1000), np.full(1000, 10.0), np.full(1000, 1.0)])
    spends = []
    for budget in (0.5, 1.0, 3.0, 50.0):
        policy, price = within_budget(effect, cost, budget)
        spend = predicted_spend(cost, policy.argmax(axis=1))
        assert spend <= budget + 1e-9
        spends.append(spend)
    assert spends == sorted(spends)
    assert within_budget(effect, cost, 50.0)[1] == 0.0


def test_uniform_within_budget():
    option, share = uniform_within_budget(np.array([0.3, 0.2]), np.array([10.0, 1.0]), 1.0)
    assert (option, share) == (2, 1.0)
    option, share = uniform_within_budget(np.array([0.3, 0.01]), np.array([2.0, 1.0]), 1.0)
    assert (option, share) == (1, 0.5)
    np.testing.assert_allclose(mixed(1, 0.5, 2, 3), [[0.5, 0.5, 0], [0.5, 0.5, 0]])


def test_bootstrap_keeps_cells_and_centres_on_the_mean():
    rng = np.random.default_rng(3)
    cell = rng.integers(0, 5, 2_000)
    values = rng.normal(size=(2_000, 1)) + cell[:, None]
    draws = bootstrap_means(values, cell, 500, seed=0)
    assert draws.mean() == pytest.approx(values.mean(), abs=0.01)
    # Cell sizes are fixed, so between-cell differences add no noise
    within = np.sqrt(sum(((cell == c).sum() / 2_000) ** 2 * values[cell == c].var() / (cell == c).sum() for c in range(5)))
    assert draws.std() == pytest.approx(within, rel=0.15)
