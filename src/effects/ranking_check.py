"""Exploratory (not in the analysis plan): why does our ranking differ from the paper's?

The paper's regression has participant effects and gives each person total weight L_c / N_gc, spread over
T = pre + 4 weeks. Its estimate is close to comparing each person's change in visits, with weight

    pre * 4 / T^2

so people with no history drop out and people with short histories count the most.
Run: python -m src.effects.ranking_check
"""

import json

import numpy as np
import pandas as pd

from src.config import load_config
from src.data.covariates import mean_visits, pre_period_covariates

HISTORY_BANDS = {"none": (0, 0), "1-12 weeks": (1, 12), "13-51 weeks": (13, 51), "52 weeks": (52, 52)}


def weighted_contrast(value: np.ndarray, weight: np.ndarray, people: pd.DataFrame, control: str) -> pd.Series:
    """Weighted arm-minus-control differences within cohort, averaged with precision-type weights."""
    cells = pd.DataFrame({"arm": people["arm"], "cohort": people["cohort_number"], "wv": weight * value, "w": weight})
    cells = cells.groupby(["arm", "cohort"])[["wv", "w"]].sum()
    cells = cells[cells["w"] > 0]
    means, total = (cells["wv"] / cells["w"]).unstack(), cells["w"].unstack()
    share = (total * total.loc[control] / (total + total.loc[control])).drop(index=control)
    gap = means.drop(index=control) - means.loc[control]
    return (share * gap).sum(axis=1) / share.sum(axis=1)


def main() -> None:
    cfg = load_config()
    people = pd.read_parquet(cfg["paths"]["participants"])
    panel = pd.read_parquet(cfg["paths"]["panel"])
    results, control = cfg["paths"]["results"], cfg["control_arm"]

    y = mean_visits(people, panel, tuple(cfg["weeks"]["intervention"])).to_numpy()
    history = pre_period_covariates(people, panel, (-4, -1))["history_visits"].to_numpy()
    pre = people["n_pre_weeks"].to_numpy()
    implied = pre * 4 / (pre + 4) ** 2
    cohort_part = (people["cohort_length"] / people["n_arm_cohort"]).to_numpy()

    paper = pd.read_csv(results / "replication.csv").query("table == 'ED6_visits_weeks_1_4'").set_index("arm")["estimate"]
    effects = pd.read_csv(results / "effects.csv").pivot(index="arm", columns="method", values="estimate")
    approximation = weighted_contrast(y - history, cohort_part * implied, people, control)

    bands = {}
    for name, (low, high) in HISTORY_BANDS.items():
        member = (pre >= low) & (pre <= high)
        bands[name] = {
            "share_of_people": float(member.mean()),
            "share_of_weight_in_paper": float((cohort_part * implied)[member].sum() / (cohort_part * implied).sum()),
        }

    ranks = pd.DataFrame({
        "paper": paper,
        "ours_length_weights": effects["regression_length_weights"],
        "ours_main": effects["regression"],
    })
    table = ranks.join(ranks.rank(ascending=False).astype(int).add_suffix("_rank")).sort_values("paper_rank")
    table.to_csv(results / "ranking_comparison.csv")

    covariance = pd.read_csv(results / "effects_covariance.csv", index_col="arm")
    ours, theirs = effects["regression"].idxmax(), paper.idxmax()
    gap = float(effects.loc[ours, "regression"] - effects.loc[theirs, "regression"])
    gap_se = float(np.sqrt(covariance.loc[ours, ours] + covariance.loc[theirs, theirs] - 2 * covariance.loc[ours, theirs]))
    second = effects["regression"].nlargest(2).index[1]
    lead = float(effects.loc[ours, "regression"] - effects.loc[second, "regression"])
    lead_se = float(np.sqrt(covariance.loc[ours, ours] + covariance.loc[second, second] - 2 * covariance.loc[ours, second]))
    summary = {
        "correlation_paper_vs_implied_weight_approximation": float(approximation.corr(paper)),
        "correlation_paper_vs_ours_length_weights": float(effects["regression_length_weights"].corr(paper)),
        "correlation_paper_vs_ours_main": float(effects["regression"].corr(paper)),
        "weight_by_history": bands,
        "largest_to_52_week_weight_ratio": float(implied.max() / (52 * 4 / 56**2)),
        "our_top_minus_paper_top": {"arms": [ours, theirs], "difference": gap, "se": gap_se},
        "our_top_minus_our_second": {"arms": [ours, second], "difference": lead, "se": lead_se},
        "paper_top_five_our_ranks": table["ours_main_rank"].head(5).to_dict(),
    }
    (results / "ranking_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
