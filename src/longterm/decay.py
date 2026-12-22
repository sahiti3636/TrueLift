"""Phase 6: do effects last after incentives stop?

Two tools:

1. The covariance between each arm's effect during (weeks 1-4) and after (e.g. weeks 5-8). The same people
   give both, so the errors are correlated. The Phase 2 estimator is linear in the outcome and its covariance
   is a quadratic form in the residuals, so

       Cov(during, after) = (Var(during + after) - Var(during) - Var(after)) / 2

   holds exactly, with every term from `estimate_effects`.

2. A joint empirical-Bayes model. For arm k the true effects (during_k, after_k) are bivariate normal with
   means (mu_d, mu_a), spreads (tau_d, tau_a) and correlation rho. Estimates add errors with the full known
   covariance. Parameters are fitted by restricted maximum likelihood. rho is the correlation between *true*
   effects: raw estimates understate it because of noise, and overstate it because of shared people.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import optimize, stats

from src.effects.ate import estimate_effects


def joint_covariance(y_during, y_after, arm, cohort, control: str, x) -> tuple[pd.Series, pd.Series, pd.DataFrame]:
    """Effects in both periods and the covariance of all 2K estimates (during arms first, then after)."""
    during = estimate_effects(y_during, arm, cohort, control, x=x)
    after = estimate_effects(y_after, arm, cohort, control, x=x)
    both = estimate_effects(np.asarray(y_during) + np.asarray(y_after), arm, cohort, control, x=x)
    cross = (both.covariance - during.covariance - after.covariance) / 2
    full = np.block([[during.covariance.to_numpy(), cross.to_numpy()],
                     [cross.to_numpy().T, after.covariance.to_numpy()]])
    names = [f"during: {a}" for a in during.estimate.index] + [f"after: {a}" for a in after.estimate.index]
    return during.estimate, after.estimate, pd.DataFrame(full, index=names, columns=names)


@dataclass
class JointShrinkage:
    mu: np.ndarray                  # average true effect, during and after
    mu_se: np.ndarray
    tau: np.ndarray                 # spread of true effects, during and after
    rho: float                      # correlation of true effects
    rho_interval: tuple[float, float]
    during: pd.Series               # posterior means
    after: pd.Series
    covariance: np.ndarray          # posterior covariance of all 2K true effects, including uncertainty in mu


def _spread(tau: np.ndarray, rho: float, k: int) -> np.ndarray:
    sigma = np.array([[tau[0] ** 2, rho * tau[0] * tau[1]], [rho * tau[0] * tau[1], tau[1] ** 2]])
    return np.kron(sigma, np.eye(k))


def _restricted_loglik(tau, rho, y, v, design) -> float:
    k = len(y) // 2
    factor = np.linalg.cholesky(v + _spread(tau, rho, k))
    xw, yw = np.linalg.solve(factor, design), np.linalg.solve(factor, y)
    information = xw.T @ xw
    residual = yw - xw @ np.linalg.solve(information, xw.T @ yw)
    return float(-np.log(np.diag(factor)).sum() - 0.5 * np.linalg.slogdet(information)[1] - 0.5 * residual @ residual)


def _fit(y, v, design, rho=None, starts=None) -> tuple[np.ndarray, float, float, np.ndarray]:
    """REML estimates of tau (and rho unless fixed). Returns tau, rho, log-likelihood and the optimiser's
    parameters (log-scaled spreads, then atanh rho), which can warm-start the next fit."""
    scale = np.std(y.reshape(2, -1), axis=1) + 1e-6

    def unpack(theta):
        tau = scale * np.exp(theta[:2])
        return tau, (np.tanh(theta[2]) if rho is None else rho)

    def loss(theta):
        tau, r = unpack(theta)
        return -_restricted_loglik(tau, r, y, v, design)

    if starts is None:
        starts = [[-1.0, -1.0, 0.5], [-0.3, -2.0, 0.0], [-2.0, -0.3, -0.5], [-1.0, -1.0, 1.5]]
    best = None
    for start in starts:
        start = list(start) if rho is None else list(start)[:2]
        result = optimize.minimize(loss, start, method="Nelder-Mead",
                                   options={"xatol": 1e-7, "fatol": 1e-10, "maxiter": 20_000})
        if best is None or result.fun < best.fun:
            best = result
    tau, r = unpack(best.x)
    return tau, float(r), -float(best.fun), best.x


def shrink_jointly(during: pd.Series, after: pd.Series, covariance: pd.DataFrame, interval: bool = True) -> JointShrinkage:
    """Posterior means of both effects for every arm under the bivariate normal model."""
    k = len(during)
    y = np.concatenate([during.to_numpy(), after.to_numpy()])
    v = covariance.to_numpy()
    design = np.kron(np.eye(2), np.ones((k, 1)))
    tau, rho, loglik, theta = _fit(y, v, design)

    rho_interval = (np.nan, np.nan)
    if interval:
        cutoff = loglik - stats.chi2.ppf(0.95, 1) / 2
        grid = np.linspace(-0.99, 0.99, 199)
        profile = np.empty(len(grid))
        # Walk outwards from the estimate, warm-starting each fit from its neighbour.
        centre = int(np.argmin(np.abs(grid - rho)))
        for steps in (range(centre, len(grid)), range(centre, -1, -1)):
            start = theta[:2]
            for i in steps:
                _, _, profile[i], start = _fit(y, v, design, rho=grid[i], starts=[start])
        inside = grid[profile >= cutoff]
        rho_interval = (float(inside.min()), float(inside.max())) if len(inside) else (rho, rho)

    spread = _spread(tau, rho, k)
    omega_inv = np.linalg.inv(v + spread)
    information = design.T @ omega_inv @ design
    mu = np.linalg.solve(information, design.T @ omega_inv @ y)
    gain = spread @ omega_inv
    mean = design @ mu + gain @ (y - design @ mu)
    carry = (np.eye(2 * k) - gain) @ design
    posterior = spread - gain @ spread + carry @ np.linalg.inv(information) @ carry.T
    return JointShrinkage(mu=mu, mu_se=np.sqrt(np.diag(np.linalg.inv(information))), tau=tau, rho=rho, rho_interval=rho_interval,
                          during=pd.Series(mean[:k], index=during.index),
                          after=pd.Series(mean[k:], index=after.index), covariance=posterior)
