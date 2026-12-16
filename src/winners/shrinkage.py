"""Empirical-Bayes shrinkage of many arm effects.

Model:  estimate = theta + error,  error ~ N(0, V) with V known
        theta_k ~ N(mu, tau^2), independent across arms

mu and tau are estimated by restricted maximum likelihood (REML).
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import optimize, stats


@dataclass
class Shrinkage:
    mu: float
    mu_se: float
    tau: float
    tau_interval: tuple[float, float]  # 95% profile-likelihood interval
    mean: pd.Series                    # posterior mean of each true effect
    covariance: pd.DataFrame           # posterior covariance, including uncertainty in mu, not in tau

    @property
    def sd(self) -> pd.Series:
        return pd.Series(np.sqrt(np.diag(self.covariance)), index=self.mean.index)


def _restricted_loglik(tau2: float, estimate: np.ndarray, v: np.ndarray) -> float:
    total = v + tau2 * np.eye(len(v))
    factor = np.linalg.cholesky(total)
    ones, y = np.linalg.solve(factor, np.ones(len(v))), np.linalg.solve(factor, estimate)
    information = ones @ ones
    residual = y - ones * (ones @ y) / information
    return float(-np.log(np.diag(factor)).sum() - 0.5 * np.log(information) - 0.5 * residual @ residual)


def fit_tau(estimate: np.ndarray, v: np.ndarray) -> float:
    """REML estimate of tau. Returns 0 when the data shows no spread beyond noise."""
    upper = 3 * np.std(estimate) + 1e-6
    result = optimize.minimize_scalar(lambda tau: -_restricted_loglik(tau**2, estimate, v),
                                      bounds=(0, upper), method="bounded", options={"xatol": 1e-6})
    at_zero = _restricted_loglik(0.0, estimate, v)
    return 0.0 if at_zero >= -result.fun else float(result.x)


def tau_interval(estimate: np.ndarray, v: np.ndarray, tau: float) -> tuple[float, float]:
    cutoff = _restricted_loglik(tau**2, estimate, v) - stats.chi2.ppf(0.95, 1) / 2

    def gap(value: float) -> float:
        return _restricted_loglik(value**2, estimate, v) - cutoff

    low = 0.0 if gap(0.0) >= 0 else optimize.brentq(gap, 0.0, tau)
    high = max(tau, 1e-3)
    while gap(high) > 0:
        high *= 2
    return float(low), float(optimize.brentq(gap, tau, high))


def shrink(estimate: pd.Series, covariance: pd.DataFrame, interval: bool = True) -> Shrinkage:
    y, v = estimate.to_numpy(float), covariance.loc[estimate.index, estimate.index].to_numpy(float)
    tau = fit_tau(y, v)
    identity = np.eye(len(y))
    inverse = np.linalg.inv(v + tau**2 * identity)
    mu_variance = 1 / inverse.sum()
    mu = mu_variance * inverse.sum(axis=0) @ y
    gain = tau**2 * inverse
    # How the posterior mean moves with mu: (I - gain) 1
    leverage = 1 - gain.sum(axis=1)
    posterior = tau**2 * (identity - gain) + mu_variance * np.outer(leverage, leverage)
    return Shrinkage(
        mu=float(mu), mu_se=float(np.sqrt(mu_variance)), tau=tau,
        tau_interval=tau_interval(y, v, tau) if interval else (np.nan, np.nan),
        mean=pd.Series(mu + gain @ (y - mu), index=estimate.index),
        covariance=pd.DataFrame(posterior, index=estimate.index, columns=estimate.index),
    )


def expected_overstatement(mu: float, tau: float, covariance: pd.DataFrame, draws: int, seed: int) -> dict:
    """Average gap between the winner's estimate and its true effect, if the fitted model is right."""
    rng = np.random.default_rng(seed)
    k = len(covariance)
    theta = mu + tau * rng.standard_normal((draws, k))
    estimate = theta + rng.standard_normal((draws, k)) @ np.linalg.cholesky(covariance.to_numpy()).T
    rows, winner = np.arange(draws), estimate.argmax(axis=1)
    gap = estimate[rows, winner] - theta[rows, winner]
    return {
        "mean_overstatement": float(gap.mean()),
        "simulation_error": float(gap.std() / np.sqrt(draws)),
        "mean_winning_estimate": float(estimate[rows, winner].mean()),
        "mean_true_effect_of_winner": float(theta[rows, winner].mean()),
        "chance_winner_is_truly_best": float((theta.argmax(axis=1) == winner).mean()),
        "mean_true_effect_of_best_arm": float(theta.max(axis=1).mean()),
    }
