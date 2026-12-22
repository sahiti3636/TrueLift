import numpy as np
import pandas as pd
import pytest

from src.longterm.decay import joint_covariance, shrink_jointly


def simulate_people(rng, n=4_000):
    """Control plus three arms; odds and baselines vary by cohort; outcomes in two periods share noise."""
    cohort = rng.integers(0, 3, n)
    odds = np.array([[0.4, 0.2, 0.2, 0.2], [0.25, 0.25, 0.25, 0.25], [0.55, 0.15, 0.15, 0.15]])[cohort]
    arm = (rng.random(n)[:, None] > np.cumsum(odds, axis=1)).sum(axis=1)
    x = rng.normal(size=(n, 1))
    person = rng.normal(size=n)
    during = 1 + 0.3 * cohort + 0.5 * x[:, 0] + 0.2 * (arm > 0) + person + rng.normal(size=n)
    after = 0.8 + 0.2 * cohort + 0.4 * x[:, 0] + 0.05 * (arm > 0) + 0.8 * person + rng.normal(size=n)
    return during, after, np.array(["c", "a1", "a2", "a3"])[arm], cohort, x


def test_cross_covariance_matches_monte_carlo():
    rng = np.random.default_rng(0)
    pairs, predicted = [], []
    for _ in range(800):
        during, after, arm, cohort, x = simulate_people(rng)
        d, a, cov = joint_covariance(during, after, arm, cohort, "c", x)
        pairs.append(np.concatenate([d.to_numpy(), a.to_numpy()]))
        predicted.append(cov.to_numpy())
    empirical = np.cov(np.array(pairs).T)
    predicted = np.mean(predicted, axis=0)
    cross_empirical, cross_predicted = empirical[:3, 3:], predicted[:3, 3:]
    same_arm = np.eye(3, dtype=bool)
    # Averages over matching entries; single Monte Carlo covariances are too noisy to compare one by one.
    assert cross_predicted[same_arm].mean() == pytest.approx(cross_empirical[same_arm].mean(), rel=0.1)
    assert cross_predicted[~same_arm].mean() == pytest.approx(cross_empirical[~same_arm].mean(), rel=0.15)


def shared_errors(k, sd=(0.05, 0.04), control=(0.03, 0.025), error_corr=0.5):
    v = np.zeros((2 * k, 2 * k))
    for i in range(2):
        for j in range(2):
            corr = 1.0 if i == j else error_corr
            block = corr * (control[i] * control[j] + sd[i] * sd[j] * np.eye(k))
            v[i * k:(i + 1) * k, j * k:(j + 1) * k] = block
    return v


def test_joint_model_recovers_true_correlation_and_calibrates():
    rng = np.random.default_rng(1)
    k, tau, rho = 40, np.array([0.07, 0.05]), 0.6
    v = shared_errors(k)
    factor = np.linalg.cholesky(v)
    sigma = np.array([[tau[0] ** 2, rho * tau[0] * tau[1]], [rho * tau[0] * tau[1], tau[1] ** 2]])
    names = [f"arm{i}" for i in range(k)]
    rhos, covered = [], []
    for _ in range(60):
        truth = np.array([0.13, 0.03]) + rng.multivariate_normal(np.zeros(2), sigma, size=k)
        estimate = np.concatenate([truth[:, 0], truth[:, 1]]) + factor @ rng.standard_normal(2 * k)
        result = shrink_jointly(pd.Series(estimate[:k], index=names), pd.Series(estimate[k:], index=names),
                                pd.DataFrame(v), interval=False)
        rhos.append(result.rho)
        sd = np.sqrt(np.diag(result.covariance))[k:]
        covered.append((np.abs(result.after.to_numpy() - truth[:, 1]) < 1.96 * sd).mean())
    assert np.median(rhos) == pytest.approx(rho, abs=0.15)
    assert np.mean(covered) == pytest.approx(0.95, abs=0.03)


def test_rho_interval_contains_estimate():
    rng = np.random.default_rng(2)
    k = 30
    v = shared_errors(k)
    estimate = np.concatenate([0.13 + rng.normal(0, 0.08, k), 0.03 + rng.normal(0, 0.06, k)])
    names = [f"arm{i}" for i in range(k)]
    result = shrink_jointly(pd.Series(estimate[:k], index=names), pd.Series(estimate[k:], index=names), pd.DataFrame(v))
    low, high = result.rho_interval
    assert -1 <= low <= result.rho <= high <= 1
