"""Phase 2: effect of every arm, as fixed in docs/analysis_plan.md.

Run: python -m src.effects.estimate
"""

import json

import numpy as np
import pandas as pd

from src.config import load_config
from src.data.covariates import mean_visits, pre_period_covariates
from src.effects.ate import ArmEffects, estimate_effects
from src.effects.multitest import benjamini_hochberg, holm
from src.viz.effects import plot_forest, plot_variance_reduction

MAIN = "regression"


def removed_from_cohort(people: pd.DataFrame, column: str) -> pd.Series:
    """People whose arm in `column` was removed from their cohort by the authors (the Advice arms)."""
    present = pd.MultiIndex.from_frame(people[["arm", "cohort_number"]].drop_duplicates())
    return ~pd.MultiIndex.from_frame(people[[column, "cohort_number"]]).isin(present)


def main() -> None:
    cfg = load_config()
    people = pd.read_parquet(cfg["paths"]["participants"])
    panel = pd.read_parquet(cfg["paths"]["panel"])
    control, results, alpha = cfg["control_arm"], cfg["paths"]["results"], cfg["alpha"]
    y = mean_visits(people, panel, tuple(cfg["weeks"]["intervention"])).to_numpy()
    x = pre_period_covariates(people, panel, tuple(cfg["covariates"]["recent_weeks"]))
    x_early = pre_period_covariates(people, panel, tuple(cfg["covariates"]["recent_weeks_sensitivity"]))

    def effects(covariates=None, *, arm="arm", keep=None, **options) -> ArmEffects:
        keep = np.ones(len(people), bool) if keep is None else keep
        return estimate_effects(
            y[keep], people.loc[keep, arm], people.loc[keep, "cohort_number"], control,
            x=None if covariates is None else covariates.to_numpy()[keep],
            cohort_length=people.loc[keep, "cohort_length"], **options,
        )

    misplaced = removed_from_cohort(people, "intended_arm")
    fits = {
        "difference_in_means": effects(),
        "cuped": effects(x[["recent_visits"]], shared_slope=True),
        MAIN: effects(x),
        "regression_length_weights": effects(x, weights="length"),
        "regression_precision_weights": effects(x, weights="precision"),
        "regression_intended_arm": effects(x, arm="intended_arm", keep=~misplaced),
        "regression_without_week_minus_1": effects(x_early),
    }

    tables = []
    for name, fit in fits.items():
        table = fit.table()
        table["p_holm"], table["p_bh"] = holm(table["p"]), benjamini_hochberg(table["p"])
        tables.append(table.reset_index().assign(method=name))
    pd.concat(tables).to_csv(results / "effects.csv", index=False)
    fits[MAIN].covariance.to_csv(results / "effects_covariance.csv")

    baseline = fits["difference_in_means"].se
    reduction = pd.DataFrame({
        name: 1 - (fits[name].se / baseline) ** 2 for name in ["cuped", MAIN]
    })
    published = pd.read_csv(results / "replication.csv").query("table == 'ED6_visits_weeks_1_4'").set_index("arm")

    def describe(name: str) -> dict:
        table, main_table = tables[list(fits).index(name)].set_index("arm"), tables[list(fits).index(MAIN)].set_index("arm")
        gap = (table["estimate"] - main_table["estimate"]).abs()
        return {
            "median_se": float(table["se"].median()),
            "significant_raw": int((table["p"] < alpha).sum()),
            "significant_bh": int((table["p_bh"] < alpha).sum()),
            "significant_holm": int((table["p_holm"] < alpha).sum()),
            "significant_and_negative_raw": int(((table["p"] < alpha) & (table["estimate"] < 0)).sum()),
            "top_arm": table["estimate"].idxmax(),
            "top_estimate": float(table["estimate"].max()),
            "estimate_range": [float(table["estimate"].min()), float(table["estimate"].max())],
            "correlation_with_main": float(table["estimate"].corr(main_table["estimate"])),
            "rank_correlation_with_main": float(table["estimate"].corr(main_table["estimate"], method="spearman")),
            "largest_change_from_main": float(gap.max()),
            "correlation_with_paper": float(table["estimate"].corr(published["published_estimate"])),
        }

    summary = {
        "methods": {name: describe(name) for name in fits},
        "median_variance_reduction": reduction.median().to_dict(),
        "variance_reduction_range": {name: [float(reduction[name].min()), float(reduction[name].max())]
                                     for name in reduction},
        "intended_arm_people_dropped": int(misplaced.sum()),
    }
    (results / "effects_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    plot_forest(tables[list(fits).index(MAIN)], alpha, results / "figures" / "effects_forest.png")
    plot_variance_reduction(reduction.rename(columns={"cuped": "CUPED", MAIN: "Regression adjustment"}),
                            results / "figures" / "variance_reduction.png")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
