"""Phase 4 tests: do predicted effects find real differences between people?

All tests use people the models never saw, and the known chance of treatment e (within cohort), so
they are valid however poor the models are. They follow Chernozhukov, Demirer, Duflo and
Fernandez-Val (2018), strategy A, and Yadlowsky et al. (2021) for the ranking curve.

Calibration (best linear predictor), weighted by 1 / (e (1 - e)):
    y = cohort effects + a B(x) + b1 (d - e) + b2 (d - e) (S(x) - mean S) + error
B is predicted visits without treatment and S the predicted effect. b1 is the average effect; b2 is 1
if S is right and 0 if S has no relation to the true effect. Heterogeneity is detected if b2 > 0
with two-sided p < 0.05.
"""

import numpy as np
import pandas as pd
from scipy import stats


def robust_wls(y: np.ndarray, design: np.ndarray, weight: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Weighted least squares with heteroskedasticity-robust (HC1) covariance."""
    root = np.sqrt(weight)
    xw, yw = design * root[:, None], y * root
    coef, *_ = np.linalg.lstsq(xw, yw, rcond=None)
    resid = yw - xw @ coef
    bread = np.linalg.pinv(xw.T @ xw)
    meat = (xw * resid[:, None] ** 2).T @ xw
    n, p = design.shape
    return coef, n / (n - p) * bread @ meat @ bread


def _controls(cohort: np.ndarray, baseline: np.ndarray) -> np.ndarray:
    levels = np.unique(cohort)
    dummies = (np.asarray(cohort)[:, None] == levels[None, :]).astype(float)
    return np.column_stack([dummies, baseline])


def rank_groups(score: np.ndarray, groups: int, seed: int) -> np.ndarray:
    """Group 0 (lowest predicted effect) to groups - 1 (highest), equal sizes, ties broken at random."""
    tiebreak = np.random.default_rng(seed).random(len(score))
    rank = np.empty(len(score), int)
    rank[np.lexsort((tiebreak, score))] = np.arange(len(score))
    return rank * groups // len(score)


def blp(y, d, e, cohort, baseline, score) -> dict:
    """Average effect and calibration slope of the predicted effects."""
    y, d, e, score = (np.asarray(v, float) for v in (y, d, e, score))
    weight = 1 / (e * (1 - e))
    centred = score - score.mean()
    if np.std(score) == 0:
        return {"ate": np.nan, "ate_se": np.nan, "slope": np.nan, "slope_se": np.nan, "slope_p": np.nan}
    design = np.column_stack([_controls(cohort, baseline), d - e, (d - e) * centred])
    coef, cov = robust_wls(y, design, weight)
    se = np.sqrt(np.diag(cov))
    return {"ate": coef[-2], "ate_se": se[-2], "slope": coef[-1], "slope_se": se[-1],
            "slope_p": 2 * stats.norm.sf(abs(coef[-1] / se[-1]))}


def gates(y, d, e, cohort, baseline, score, groups: int, seed: int) -> tuple[pd.DataFrame, dict]:
    """Average effect within each group of predicted effect, and highest minus lowest group."""
    y, d, e, score = (np.asarray(v, float) for v in (y, d, e, score))
    group = rank_groups(score, groups, seed)
    indicator = (group[:, None] == np.arange(groups)[None, :]).astype(float)
    design = np.column_stack([_controls(cohort, baseline), (d - e)[:, None] * indicator])
    coef, cov = robust_wls(y, design, 1 / (e * (1 - e)))
    effect, cov = coef[-groups:], cov[-groups:, -groups:]
    table = pd.DataFrame({
        "group": np.arange(1, groups + 1), "estimate": effect, "se": np.sqrt(np.diag(cov)),
        "mean_predicted": [score[group == g].mean() for g in range(groups)],
        "n": np.bincount(group, minlength=groups),
    })
    contrast = np.zeros(groups)
    contrast[[0, -1]] = -1, 1
    gap, gap_se = contrast @ effect, np.sqrt(contrast @ cov @ contrast)
    return table, {"top_minus_bottom": gap, "top_minus_bottom_se": gap_se,
                   "top_minus_bottom_p": 2 * stats.norm.sf(abs(gap / gap_se))}


def characteristics(features: pd.DataFrame, score, groups: int, seed: int) -> pd.DataFrame:
    """Mean of each feature in the lowest and highest group of predicted effect (descriptive)."""
    group = rank_groups(np.asarray(score, float), groups, seed)
    return pd.DataFrame({"lowest_group": features[group == 0].mean(), "highest_group": features[group == groups - 1].mean(),
                         "everyone": features.mean()})


def _toc(scores_sorted: np.ndarray, counts_sorted: np.ndarray, q_grid: np.ndarray) -> tuple[float, float, np.ndarray]:
    """AUTOC, Qini and the TOC curve on q_grid, for people sorted by predicted effect (highest first).

    counts are bootstrap multiplicities (all 1 for the actual sample).
    """
    n = counts_sorted.sum()
    cum_n = np.cumsum(counts_sorted)
    cum_mean = np.cumsum(counts_sorted * scores_sorted) / np.maximum(cum_n, 1)
    toc = np.where(cum_n > 0, cum_mean - cum_mean[-1], 0.0)
    share = counts_sorted / n
    q = cum_n / n
    curve = toc[np.minimum(np.searchsorted(q, q_grid), len(q) - 1)]
    return float(share @ toc), float(share @ (q * toc)), curve


def rate(scores, priority, cell, draws: int, seed: int, q_grid=None) -> tuple[dict, pd.DataFrame]:
    """Rank-weighted average treatment effect (AUTOC and Qini) with a bootstrap within cells.

    TOC(q) is the average effect among the top q share by predicted effect, minus the average effect
    for everyone. With no real heterogeneity both summaries are about zero.
    """
    scores, priority = np.asarray(scores, float), np.asarray(priority, float)
    q_grid = np.linspace(0.05, 1, 20) if q_grid is None else q_grid
    rng = np.random.default_rng(seed)
    order = np.lexsort((rng.random(len(priority)), -priority))
    sorted_scores = scores[order]
    autoc, qini, curve = _toc(sorted_scores, np.ones(len(scores)), q_grid)

    # Resample people within each cell, as in the design.
    cell = np.unique(np.asarray(cell), return_inverse=True)[1]
    by_cell = np.argsort(cell, kind="stable")
    sizes = np.bincount(cell)
    start = np.repeat(np.cumsum(sizes) - sizes, sizes)
    size = np.repeat(sizes, sizes)
    position_in_order = np.empty(len(order), int)
    position_in_order[order] = np.arange(len(order))
    boot = np.empty((draws, 2 + len(q_grid)))
    for b in range(draws):
        picked = by_cell[start + (rng.random(len(cell)) * size).astype(int)]
        counts = np.bincount(position_in_order[picked], minlength=len(order)).astype(float)
        a, qn, c = _toc(sorted_scores, counts, q_grid)
        boot[b] = [a, qn, *c]
    autoc_se, qini_se = boot[:, 0].std(ddof=1), boot[:, 1].std(ddof=1)
    summary = {"autoc": autoc, "autoc_se": autoc_se, "autoc_p": 2 * stats.norm.sf(abs(autoc / autoc_se)),
               "qini": qini, "qini_se": qini_se, "qini_p": 2 * stats.norm.sf(abs(qini / qini_se))}
    toc = pd.DataFrame({"q": q_grid, "toc": curve, "low": np.percentile(boot[:, 2:], 2.5, axis=0),
                        "high": np.percentile(boot[:, 2:], 97.5, axis=0)})
    return summary, toc

