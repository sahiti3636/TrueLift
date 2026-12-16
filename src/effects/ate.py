"""Phase 2 estimators: the effect of each arm against control, averaged over cohorts.

For arm k with cohort shares w_kc, every estimator has the form

    effect_k = sum_c w_kc * (m_kc - m_0c),     m_kc = ybar_kc - b_k' (xbar_kc - xbar_c)

where xbar_c is the cohort mean over all arms. The estimators differ only in the slope b_k:

    difference in means     b_k = 0
    CUPED                   one covariate, one slope shared by all arms
    regression adjustment   all covariates, a separate slope per arm (Lin 2013)
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

WEIGHTS = ("people", "length", "precision")


@dataclass
class ArmEffects:
    """Effects against control with their joint covariance (arms share one control group)."""

    estimate: pd.Series
    covariance: pd.DataFrame

    @property
    def se(self) -> pd.Series:
        return pd.Series(np.sqrt(np.diag(self.covariance)), index=self.estimate.index)

    def table(self) -> pd.DataFrame:
        half_width = stats.norm.ppf(0.975) * self.se
        return pd.DataFrame({
            "estimate": self.estimate, "se": self.se,
            "ci_low": self.estimate - half_width, "ci_high": self.estimate + half_width,
            "p": 2 * stats.norm.sf((self.estimate / self.se).abs()),
        })


def cohort_shares(counts: np.ndarray, control: int, weights: str, length: np.ndarray) -> np.ndarray:
    """Arm x cohort weights that sum to 1 per arm, using only cohorts with both arm and control."""
    control_counts = counts[control]
    if weights == "people":
        raw = np.broadcast_to(counts.sum(axis=0), counts.shape).astype(float)
    elif weights == "length":
        raw = np.broadcast_to(length, counts.shape).astype(float)
    elif weights == "precision":
        with np.errstate(divide="ignore", invalid="ignore"):
            raw = np.nan_to_num(counts * control_counts / (counts + control_counts))
    else:
        raise ValueError(f"weights must be one of {WEIGHTS}")
    raw = np.where((counts > 0) & (control_counts > 0), raw, 0.0)
    return raw / raw.sum(axis=1, keepdims=True)


def estimate_effects(
    y: np.ndarray, arm: np.ndarray, cohort: np.ndarray, control: str, *,
    x: np.ndarray | None = None, shared_slope: bool = False,
    weights: str = "people", cohort_length: np.ndarray | None = None,
) -> ArmEffects:
    """Estimate all arm effects at once.

    y, arm, cohort, x and cohort_length are aligned by participant. Residual variance is estimated
    per arm and pooled over cohorts, because many arm-cohort cells hold only a few people.
    """
    y = np.asarray(y, float)
    x = np.empty((len(y), 0)) if x is None else np.asarray(x, float).reshape(len(y), -1)
    arm_code, arms = pd.factorize(np.asarray(arm), sort=True)
    cohort_code, cohorts = pd.factorize(np.asarray(cohort), sort=True)
    n_arms, n_cohorts, p = len(arms), len(cohorts), x.shape[1]
    control_code = int(np.flatnonzero(arms == control)[0])

    cell = arm_code * n_cohorts + cohort_code
    n_cells = n_arms * n_cohorts
    counts = np.bincount(cell, minlength=n_cells).reshape(n_arms, n_cohorts)

    def cell_means(values: np.ndarray) -> np.ndarray:
        return np.bincount(cell, values, n_cells).reshape(n_arms, n_cohorts) / np.maximum(counts, 1)

    y_means = cell_means(y)
    x_means = np.stack([cell_means(column) for column in x.T], axis=-1) if p else np.zeros((n_arms, n_cohorts, 0))
    cohort_size = counts.sum(axis=0)
    x_gap = x_means - (x_means * counts[..., None]).sum(axis=0) / cohort_size[:, None]
    y_within = y - y_means.ravel()[cell]
    x_within = x - x_means.reshape(n_cells, p)[cell]

    length = np.ones(n_cohorts)
    if cohort_length is not None:
        length[cohort_code] = cohort_length
    share = cohort_shares(counts, control_code, weights, length)

    slope = np.zeros((n_arms, p))
    slope_bread = np.zeros((n_arms, p, p))
    if p and shared_slope:
        slope[:] = np.linalg.solve(x_within.T @ x_within, x_within.T @ y_within)

    residual_variance = np.zeros(n_arms)
    order = np.argsort(arm_code, kind="stable")
    for k, rows in enumerate(np.split(order, np.cumsum(np.bincount(arm_code, minlength=n_arms))[:-1])):
        if p and not shared_slope:
            # pinv: a covariate can be constant within an arm in small subsamples
            slope_bread[k] = np.linalg.pinv(x_within[rows].T @ x_within[rows], hermitian=True)
            slope[k] = slope_bread[k] @ x_within[rows].T @ y_within[rows]
        residual = y_within[rows] - x_within[rows] @ slope[k]
        used = (counts[k] > 0).sum() + (0 if shared_slope else p)
        residual_variance[k] = residual @ residual / (len(rows) - used)

    adjusted = y_means - np.einsum("kcp,kp->kc", x_gap, slope)
    treated = np.delete(np.arange(n_arms), control_code)
    w = share[treated]
    estimate = (w * (adjusted[treated] - adjusted[control_code])).sum(axis=1)

    # Given the covariates, cell means and within-cell slopes are independent, so their variances add.
    inverse_counts = 1 / np.maximum(counts, 1)
    own_gap = np.einsum("kc,kcp->kp", w, x_gap[treated])
    own = residual_variance[treated] * (
        (w**2 * inverse_counts[treated]).sum(axis=1)
        + np.einsum("kp,kpq,kq->k", own_gap, slope_bread[treated], own_gap)
    )
    control_gap = w @ x_gap[control_code]
    from_control = residual_variance[control_code] * (
        (w * inverse_counts[control_code]) @ w.T + control_gap @ slope_bread[control_code] @ control_gap.T
    )
    names = pd.Index(arms[treated], name="arm")
    return ArmEffects(
        estimate=pd.Series(estimate, index=names),
        covariance=pd.DataFrame(from_control + np.diag(own), index=names, columns=names),
    )
