"""The authors' main regression: weighted least squares with participant and cohort-week effects.

    visits ~ arm x period | participant + cohort:week,  clustered by participant

Port of meta_regression() in main_analysis.R, which uses lfe::felm. Participants belong to one
cohort, so both sets of fixed effects can be removed exactly, one cohort at a time.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class FixedEffectsFit:
    """Estimates against the reference arm, indexed by (period, arm)."""

    estimate: pd.Series
    covariance: pd.DataFrame
    r_squared_adjusted: float
    n_rows: int
    n_participants: int

    @property
    def se(self) -> pd.Series:
        return pd.Series(np.sqrt(np.diag(self.covariance)), index=self.estimate.index)

    def wald(self, period: str, equal_only: bool) -> tuple[float, int, float]:
        """Joint F-test for one period: all effects equal each other, or all equal zero."""
        beta = self.estimate[period].to_numpy()
        covariance = self.covariance.loc[period, period].to_numpy()
        contrasts = np.eye(len(beta))
        if equal_only:
            contrasts = contrasts[1:] - contrasts[0]
        difference = contrasts @ beta
        q = len(contrasts)
        f = difference @ np.linalg.solve(contrasts @ covariance @ contrasts.T, difference) / q
        return float(f), q, float(stats.f.sf(f, q, self.n_participants - 1))


def _demean(matrix: np.ndarray, group: np.ndarray, n_groups: int) -> np.ndarray:
    counts = np.bincount(group, minlength=n_groups)
    sums = np.column_stack([np.bincount(group, column, minlength=n_groups) for column in matrix.T])
    return matrix - (sums / counts[:, None])[group]


def authors_weight(rows: pd.DataFrame) -> pd.Series:
    """L_c / (T_i * N_gc): arms equal within a cohort, cohorts proportional to their length.

    T_i is the participant's number of rows in this regression (main_analysis.R:18-20).
    """
    n_rows = rows.groupby("participant_id")["week"].transform("size")
    n_cell = rows.groupby(["arm", "cohort"])["participant_id"].transform("nunique")
    return rows["cohort_length"] / (n_rows * n_cell)


def fit(rows: pd.DataFrame, outcome: str, periods: dict[str, tuple[int, int]], control: str) -> FixedEffectsFit:
    """Fit the regression.

    rows: participant-weeks with participant_id, week, arm, cohort, cohort_length and the outcome.
    periods: named week ranges (inclusive). Each gets its own effect for every arm. All other
        weeks in `rows` form the baseline.
    """
    arms = sorted(set(rows["arm"]) - {control})
    terms = pd.MultiIndex.from_product([list(periods), arms], names=["period", "arm"])
    arm_position = {arm: i for i, arm in enumerate(arms)}
    k = len(terms)

    rows = rows.assign(weight=authors_weight(rows))
    total_weight = rows["weight"].sum()
    grand_mean = (rows["weight"] * rows[outcome]).sum() / total_weight
    total_ss = float((rows["weight"] * (rows[outcome] - grand_mean) ** 2).sum())

    xwx, xwy, yty = np.zeros((k, k)), np.zeros(k), 0.0
    pieces, n_week_effects = [], 0
    for _, cohort in rows.groupby("cohort", sort=False):
        person, people = pd.factorize(cohort["participant_id"])
        week = cohort["week"].to_numpy()
        arm = cohort["arm"].map(arm_position).to_numpy(float)  # NaN for control

        x = np.zeros((len(cohort), k))
        for p, (first, last) in enumerate(periods.values()):
            hit = np.flatnonzero((week >= first) & (week <= last) & ~np.isnan(arm))
            x[hit, p * len(arms) + arm[hit].astype(int)] = 1.0
        y = cohort[outcome].to_numpy(float)[:, None]
        weeks = (week[:, None] == np.unique(week)[1:]).astype(float)

        # The weight is constant within a participant, so a plain mean removes participant effects.
        xy = _demean(np.hstack([x, y]), person, len(people))
        weeks = _demean(weeks, person, len(people))
        w = cohort["weight"].to_numpy()[:, None]
        coef = np.linalg.lstsq(weeks.T @ (w * weeks), weeks.T @ (w * xy), rcond=None)[0]
        xy -= weeks @ coef

        x, y = xy[:, :k], xy[:, k]
        xwx += x.T @ (w * x)
        xwy += x.T @ (w[:, 0] * y)
        yty += float((w[:, 0] * y**2).sum())
        n_week_effects += weeks.shape[1]
        pieces.append((x, y, w[:, 0], person, len(people)))

    bread = np.linalg.inv(xwx)
    beta = bread @ xwy

    meat = np.zeros((k, k))
    for x, y, w, person, n_people in pieces:
        score = x * (w * (y - x @ beta))[:, None]
        by_person = np.column_stack([np.bincount(person, column, minlength=n_people) for column in score.T])
        meat += by_person.T @ by_person

    n, groups = len(rows), rows["participant_id"].nunique()
    # Participant effects are nested in the clusters, so they do not count towards the clustered
    # correction (the usual convention; it reproduces the authors' lfe::felm standard errors).
    correction = groups / (groups - 1) * (n - 1) / (n - k - n_week_effects)
    covariance = correction * bread @ meat @ bread
    return FixedEffectsFit(
        estimate=pd.Series(beta, index=terms),
        covariance=pd.DataFrame(covariance, index=terms, columns=terms),
        r_squared_adjusted=1 - (yty - beta @ xwy) / total_ss * (n - 1) / (n - k - groups - n_week_effects),
        n_rows=n,
        n_participants=groups,
    )
