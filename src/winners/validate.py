"""Split-sample check: pick a winner on one half of the data, then re-measure it on the other."""

import numpy as np
import pandas as pd
from scipy import stats

from src.effects.ate import estimate_effects
from src.winners.shrinkage import shrink


def half_split(cell: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """True for half the people in every cell. Odd cells give the extra person to a random side."""
    order = np.lexsort((rng.random(len(cell)), cell))
    sizes = np.bincount(cell)
    start = np.repeat(np.cumsum(sizes) - sizes, sizes)
    position = np.arange(len(cell)) - start
    extra = rng.integers(0, 2, len(sizes))
    first_half = position < np.repeat((sizes + extra) // 2, sizes)
    side = np.empty(len(cell), bool)
    side[order] = first_half
    return side


def one_split(y, arm, cohort, x, control, side) -> dict:
    a = estimate_effects(y[side], arm[side], cohort[side], control, x=x[side])
    b = estimate_effects(y[~side], arm[~side], cohort[~side], control, x=x[~side])
    shrunk = shrink(a.estimate, a.covariance, interval=False)
    z = stats.norm.ppf(0.975)
    arms = pd.DataFrame({
        "raw": a.estimate, "shrunk": shrunk.mean, "check": b.estimate,
        "raw_se": a.se, "shrunk_sd": shrunk.sd, "check_se": b.se,
    })
    for name, error in [("raw", "raw_se"), ("shrunk", "shrunk_sd")]:
        # The second half is itself noisy, so the interval is widened by its error.
        width = z * np.hypot(arms[error], arms["check_se"])
        arms[f"{name}_covered"] = (arms[name] - arms["check"]).abs() <= width
    winner, shrunk_winner = arms["raw"].idxmax(), arms["shrunk"].idxmax()
    top = arms.loc[winner]
    row = {
        "winner": winner, "winner_second_half": arms["check"].idxmax(), "shrunk_winner": shrunk_winner,
        "raw": top["raw"], "shrunk": top["shrunk"], "check": top["check"],
        "raw_covered": top["raw_covered"], "shrunk_covered": top["shrunk_covered"],
        "check_of_shrunk_winner": arms.loc[shrunk_winner, "check"],
        "rank_in_second_half": int(arms["check"].rank(ascending=False)[winner]),
        "top_five_shared": len(set(arms["raw"].nlargest(5).index) & set(arms["check"].nlargest(5).index)),
        # Squared distance to the second half, minus that half's own noise, estimates the error vs the truth.
        "mse_raw": ((arms["raw"] - arms["check"]) ** 2 - arms["check_se"] ** 2).mean(),
        "mse_shrunk": ((arms["shrunk"] - arms["check"]) ** 2 - arms["check_se"] ** 2).mean(),
        "coverage_all_raw": arms["raw_covered"].mean(), "coverage_all_shrunk": arms["shrunk_covered"].mean(),
        "tau": shrunk.tau,
    }
    return row


def repeated_splits(y, arm, cohort, x, control: str, n_splits: int, seed: int) -> pd.DataFrame:
    y, x, arm, cohort = np.asarray(y, float), np.asarray(x, float), np.asarray(arm), np.asarray(cohort)
    cell = pd.MultiIndex.from_arrays([arm, cohort]).factorize()[0]
    streams = np.random.SeedSequence(seed).spawn(n_splits)
    return pd.DataFrame([
        one_split(y, arm, cohort, x, control, half_split(cell, np.random.default_rng(stream))) for stream in streams
    ])
