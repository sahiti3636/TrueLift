"""Precision of the planned analyses, computed before looking at any new arm result.

Uses group sizes for every arm, but outcomes for the control group only.
Run: python -m src.effects.design
"""

import json

import numpy as np
import pandas as pd
from scipy import stats

from src.config import load_config


def pre_period_covariates(people: pd.DataFrame, panel: pd.DataFrame, recent: tuple[int, int]) -> pd.DataFrame:
    """Pre-treatment covariates, indexed by participant. Missing history counts as 0 visits."""
    ids = people["participant_id"]
    before = panel[panel["week"] < 0]
    in_window = before[before["week"].between(*recent)]
    recent_total = in_window.groupby("participant_id")["visits"].sum()
    return pd.DataFrame({
        "recent_visits": (recent_total / (recent[1] - recent[0] + 1)).reindex(ids).fillna(0.0).to_numpy(),
        "history_visits": before.groupby("participant_id")["visits"].mean().reindex(ids).fillna(0.0).to_numpy(),
        "no_history": (people["n_pre_weeks"] == 0).to_numpy(float),
        "n_pre_weeks": people["n_pre_weeks"].to_numpy(float),
        "new_member": people["new_member"].to_numpy(float),
        "age": people["age"].to_numpy(float),
        "female": people["gender"].eq("F").to_numpy(float),
    }, index=pd.Index(ids, name="participant_id"))


def residual_variance(y: pd.Series, x: pd.DataFrame, cohort: pd.Series) -> float:
    """Variance of y left after cohort means and a linear adjustment for x."""
    data = pd.concat([y.rename("y"), x], axis=1).astype(float)
    data -= data.groupby(cohort).transform("mean")
    residual = data["y"].to_numpy()
    if x.shape[1]:
        design = data[x.columns].to_numpy()
        residual = residual - design @ np.linalg.lstsq(design, residual, rcond=None)[0]
    return float((residual**2).sum() / (len(data) - cohort.nunique() - x.shape[1]))


def contrast_se(n_arm: pd.Series, n_control: pd.Series, weight: pd.Series, variance: float) -> float:
    """SE of a cohort-weighted arm-minus-control difference. Cohorts without the arm are dropped."""
    keep = (n_arm > 0) & (n_control > 0)
    share = weight[keep] / weight[keep].sum()
    return float(np.sqrt(variance * (share**2 * (1 / n_arm[keep] + 1 / n_control[keep])).sum()))


def main() -> None:
    cfg = load_config()
    people = pd.read_parquet(cfg["paths"]["participants"])
    panel = pd.read_parquet(cfg["paths"]["panel"])
    split = pd.read_parquet(cfg["paths"]["split"])
    people = people.merge(split, on="participant_id", validate="1:1")
    control = cfg["control_arm"]

    x = pre_period_covariates(people, panel, tuple(cfg["covariates"]["recent_weeks"]))
    controls = people[people["arm"] == control].set_index("participant_id")
    first, last = cfg["weeks"]["intervention"]
    y = panel[panel["week"].between(first, last)].groupby("participant_id")["visits"].mean().loc[controls.index]
    x, cohort = x.loc[controls.index], controls["cohort_number"]
    raw = residual_variance(y, x[[]], cohort)
    adjusted = residual_variance(y, x, cohort)

    counts = pd.crosstab(people["arm"], people["cohort_number"])
    evaluation = people[people["split"] == "evaluation"]
    counts_eval = pd.crosstab(evaluation["arm"], evaluation["cohort_number"])
    length = people.groupby("cohort_number")["cohort_length"].first()
    size = counts.sum()
    arms = counts.index.drop(control)

    rows = []
    for arm in arms:
        n, n0 = counts.loc[arm], counts.loc[control]
        rows.append({
            "arm": arm, "n": int(n.sum()),
            "se_length_weights": contrast_se(n, n0, length, adjusted),
            "se_people_weights": contrast_se(n, n0, size, adjusted),
            "se_precision_weights": contrast_se(n, n0, n * n0 / (n + n0), adjusted),
            "se_people_weights_evaluation_half": contrast_se(counts_eval.loc[arm], counts_eval.loc[control], size, adjusted),
        })
    table = pd.DataFrame(rows).sort_values("se_people_weights")
    table.to_csv(cfg["paths"]["results"] / "design_precision.csv", index=False)

    power = stats.norm.ppf(0.975) + stats.norm.ppf(0.8)
    pooled = contrast_se(counts_eval.loc[arms].sum(), counts_eval.loc[control], size, adjusted)
    one_arm = float(table["se_people_weights_evaluation_half"].median())
    summary = {
        "control_variance": raw,
        "share_of_variance_removed": {
            "recent_visits_only": 1 - residual_variance(y, x[["recent_visits"]], cohort) / raw,
            "all_covariates": 1 - adjusted / raw,
        },
        "median_se": {name: float(table[f"se_{name}"].median())
                      for name in ["length_weights", "people_weights", "precision_weights"]},
        # Compare the effect in two equal halves of the evaluation split: each half has twice the
        # variance, and the difference doubles it again, so the SE is twice the overall one.
        "detectable_gap_between_halves_one_arm": 2 * power * one_arm,
        "detectable_gap_between_halves_any_programme": 2 * power * pooled,
    }
    (cfg["paths"]["results"] / "design_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
