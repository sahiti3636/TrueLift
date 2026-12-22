"""Phase 5: value of a policy on people it was not built from.

For person i, option k, assignment probability p_ik within their cohort and outcome model mu_k:

    doubly robust   G_ik = mu_k(x_i) + 1{A_i = k} / p_ik * (y_i - mu_k(x_i))
    IPW             G_ik = 1{A_i = k} / p_ik * y_i

The value of a policy P (rows of assignment probabilities) is mean_i sum_k P_ik G_ik. Both are unbiased
when p is right; the doubly robust version is less noisy when mu is good. People in arms that are not
options still count, through mu only in the doubly robust version.
"""

import numpy as np


def contributions(y, received, propensity, mu=None) -> np.ndarray:
    """n x options matrix of G_ik. received is the option column each person got, or -1 for other arms.

    mu=None gives IPW.
    """
    y, received, propensity = np.asarray(y, float), np.asarray(received), np.asarray(propensity, float)
    n, options = propensity.shape
    got = received[:, None] == np.arange(options)[None, :]
    if np.any(got & (propensity <= 0)):
        raise ValueError("someone received an option with zero probability in their cohort")
    weight = np.where(got, 1 / np.where(propensity > 0, propensity, 1), 0.0)
    if mu is None:
        return weight * y[:, None]
    mu = np.asarray(mu, float)
    return mu + weight * (y[:, None] - mu)


def per_person(policy: np.ndarray, contribution: np.ndarray) -> np.ndarray:
    """Each person's term in the policy value; its mean is the value."""
    return (policy * contribution).sum(axis=1)


def bootstrap_means(columns: np.ndarray, cell, draws: int, seed: int, chunk: int = 100) -> np.ndarray:
    """draws x columns matrix of means, resampling people within each cell (arm x cohort)."""
    columns = np.asarray(columns, float)
    cell = np.unique(np.asarray(cell), return_inverse=True)[1]
    by_cell = np.argsort(cell, kind="stable")
    sizes = np.bincount(cell)
    start, size = np.repeat(np.cumsum(sizes) - sizes, sizes), np.repeat(sizes, sizes)
    rng = np.random.default_rng(seed)
    n = len(cell)
    out = np.empty((draws, columns.shape[1]))
    for first in range(0, draws, chunk):
        block = min(chunk, draws - first)
        counts = np.zeros((block, n))
        for b in range(block):
            picked = by_cell[start + (rng.random(n) * size).astype(int)]
            counts[b] = np.bincount(picked, minlength=n)
        out[first:first + block] = counts @ columns / n
    return out
