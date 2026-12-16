"""Pre-treatment covariates and outcomes, one row per participant."""

import pandas as pd

COVARIATES = ["recent_visits", "history_visits", "no_history", "n_pre_weeks", "new_member", "age", "female"]


def pre_period_covariates(people: pd.DataFrame, panel: pd.DataFrame, recent: tuple[int, int]) -> pd.DataFrame:
    """Covariates indexed by participant_id.

    recent: first and last week of the recent-visits window. No covariate uses any later week, so
    (-5, -2) removes week -1 everywhere. Missing history counts as 0 visits.
    """
    first, last = recent
    ids = people["participant_id"]
    history = panel[panel["week"] <= last].groupby("participant_id")["visits"]
    recent_total = panel[panel["week"].between(first, last)].groupby("participant_id")["visits"].sum()
    n_weeks = history.size().reindex(ids).fillna(0)
    return pd.DataFrame({
        "recent_visits": (recent_total / (last - first + 1)).reindex(ids).fillna(0.0).to_numpy(),
        "history_visits": history.mean().reindex(ids).fillna(0.0).to_numpy(),
        "no_history": (n_weeks == 0).to_numpy(float),
        "n_pre_weeks": n_weeks.to_numpy(float),
        "new_member": people["new_member"].to_numpy(float),
        "age": people["age"].to_numpy(float),
        "female": people["gender"].eq("F").to_numpy(float),
    }, index=pd.Index(ids, name="participant_id"))[COVARIATES]


def mean_visits(people: pd.DataFrame, panel: pd.DataFrame, weeks: tuple[int, int]) -> pd.Series:
    """Mean weekly visits over an inclusive week range, in the row order of `people`."""
    means = panel[panel["week"].between(*weeks)].groupby("participant_id")["visits"].mean()
    return means.loc[people["participant_id"]]
