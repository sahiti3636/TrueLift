"""Phase 3: how much does the winning arm overstate its effect? Follows docs/analysis_plan.md.

Run: python -m src.winners.analyse
"""

import json

import numpy as np
import pandas as pd

from src.config import load_config
from src.data.covariates import mean_visits, pre_period_covariates
from src.effects.ate import estimate_effects
from src.effects.fixed_effects import fit as fit_paper_regression
from src.viz.winners import plot_shrinkage, plot_splits
from src.winners.shrinkage import expected_overstatement, shrink
from src.winners.validate import repeated_splits


def describe(estimate: pd.Series, covariance: pd.DataFrame, control_mean: float, cfg: dict) -> tuple[dict, pd.DataFrame]:
    result = shrink(estimate, covariance)
    table = pd.DataFrame({
        "raw": estimate, "raw_se": np.sqrt(np.diag(covariance)), "shrunk": result.mean, "shrunk_sd": result.sd,
        "shrunk_low": result.mean - 1.96 * result.sd, "shrunk_high": result.mean + 1.96 * result.sd,
        "raw_rank": estimate.rank(ascending=False).astype(int),
        "shrunk_rank": result.mean.rank(ascending=False).astype(int),
    }).sort_values("raw", ascending=False)
    winner = estimate.idxmax()
    simulated = expected_overstatement(result.mu, result.tau, covariance, cfg["winners"]["simulations"], cfg["seed"])

    # Chance each arm is truly best, from posterior draws
    draws = np.random.default_rng(cfg["seed"]).multivariate_normal(
        result.mean, result.covariance, size=cfg["winners"]["simulations"], method="cholesky")
    table["chance_truly_best"] = pd.Series(
        np.bincount(draws.argmax(axis=1), minlength=len(estimate)) / len(draws), index=estimate.index)
    summary = {
        "mean_effect_mu": result.mu, "mean_effect_se": result.mu_se,
        "spread_tau": result.tau, "spread_tau_95": list(result.tau_interval),
        "winner": winner, "winner_raw": float(estimate[winner]), "winner_shrunk": float(result.mean[winner]),
        "winner_shrunk_95": [float(table.loc[winner, "shrunk_low"]), float(table.loc[winner, "shrunk_high"])],
        "winner_raw_lift": float(estimate[winner] / control_mean),
        "winner_shrunk_lift": float(result.mean[winner] / control_mean),
        "share_of_raw_effect_removed": float(1 - result.mean[winner] / estimate[winner]),
        "winner_after_shrinkage": result.mean.idxmax(),
        "chance_winner_is_truly_best": float(table.loc[winner, "chance_truly_best"]),
        "top_five_raw": estimate.nlargest(5).index.tolist(),
        "top_five_shrunk": result.mean.nlargest(5).index.tolist(),
        "arms_with_interval_above_zero": int((table["shrunk_low"] > 0).sum()),
        "simulation": simulated,
    }
    return summary, table


def describe_splits(splits: pd.DataFrame) -> dict:
    raw, shrunk = splits["raw"] - splits["check"], splits["shrunk"] - splits["check"]
    most_common = splits["winner"].value_counts(normalize=True)
    return {
        "splits": len(splits),
        "mean_first_half_estimate": float(splits["raw"].mean()),
        "mean_shrunk_estimate": float(splits["shrunk"].mean()),
        "mean_second_half_estimate": float(splits["check"].mean()),
        "overstatement_raw": {"mean": float(raw.mean()), "p10": float(raw.quantile(0.1)), "p90": float(raw.quantile(0.9)),
                              "share_of_splits_positive": float((raw > 0).mean())},
        "overstatement_shrunk": {"mean": float(shrunk.mean()), "p10": float(shrunk.quantile(0.1)),
                                 "p90": float(shrunk.quantile(0.9))},
        "overstatement_relative_to_second_half": float(raw.mean() / splits["check"].mean()),
        # Below zero, the shrunken estimate is too cautious, so compare the size of the two errors.
        "reduction_in_absolute_bias": float(1 - abs(shrunk.mean()) / abs(raw.mean())),
        "reduction_in_mse": float(1 - splits["mse_shrunk"].mean() / splits["mse_raw"].mean()),
        "mse_raw": float(splits["mse_raw"].mean()), "mse_shrunk": float(splits["mse_shrunk"].mean()),
        "coverage_winner": {"raw": float(splits["raw_covered"].mean()), "shrunk": float(splits["shrunk_covered"].mean())},
        "coverage_all_arms": {"raw": float(splits["coverage_all_raw"].mean()),
                              "shrunk": float(splits["coverage_all_shrunk"].mean())},
        "same_winner_in_both_halves": float((splits["winner"] == splits["winner_second_half"]).mean()),
        "median_rank_of_winner_in_second_half": float(splits["rank_in_second_half"].median()),
        "mean_top_five_shared": float(splits["top_five_shared"].mean()),
        "shrinkage_changes_winner": float((splits["winner"] != splits["shrunk_winner"]).mean()),
        "second_half_gain_from_shrunk_pick": float((splits["check_of_shrunk_winner"] - splits["check"]).mean()),
        "different_winners": int(splits["winner"].nunique()),
        "most_common_winners": most_common.head(5).to_dict(),
        "share_tau_zero": float((splits["tau"] < 1e-4).mean()),
    }


def main() -> None:
    cfg = load_config()
    people = pd.read_parquet(cfg["paths"]["participants"])
    panel = pd.read_parquet(cfg["paths"]["panel"])
    results, control = cfg["paths"]["results"], cfg["control_arm"]
    weeks = tuple(cfg["weeks"]["intervention"])

    y = mean_visits(people, panel, weeks).to_numpy()
    x = pre_period_covariates(people, panel, tuple(cfg["covariates"]["recent_weeks"])).to_numpy()
    arm, cohort = people["arm"].to_numpy(), people["cohort_number"].to_numpy()
    control_mean = float(y[arm == control].mean())

    main_fit = estimate_effects(y, arm, cohort, control, x=x)
    rows = panel[panel["week"] <= weeks[1]].merge(
        people[["participant_id", "arm", "cohort", "cohort_length"]], on="participant_id")
    paper_fit = fit_paper_regression(rows, "visits", {"during": weeks}, control)
    paper_estimate = paper_fit.estimate["during"]
    paper_covariance = paper_fit.covariance.loc["during", "during"]

    summary, tables = {"control_mean_visits": control_mean}, []
    for name, estimate, covariance in [
        ("main", main_fit.estimate, main_fit.covariance),
        ("main_independent_errors", main_fit.estimate,
         pd.DataFrame(np.diag(np.diag(main_fit.covariance)), index=main_fit.estimate.index, columns=main_fit.estimate.index)),
        ("paper", paper_estimate, paper_covariance),
    ]:
        summary[name], table = describe(estimate, covariance, control_mean, cfg)
        tables.append(table.rename_axis("arm").reset_index().assign(analysis=name))
    pd.concat(tables).to_csv(results / "winners_shrinkage.csv", index=False)

    splits = repeated_splits(y, arm, cohort, x, control, cfg["winners"]["repeated_splits"], cfg["seed"])
    splits.to_csv(results / "winners_splits.csv", index=False, float_format="%.6f")
    summary["split_sample"] = describe_splits(splits)
    # Exploratory: does the full-sample model predict the overstatement seen in half-samples?
    summary["split_sample"]["model_prediction_for_half_samples"] = expected_overstatement(
        summary["main"]["mean_effect_mu"], summary["main"]["spread_tau"], 2 * main_fit.covariance,
        cfg["winners"]["simulations"], cfg["seed"])
    (results / "winners_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    plot_shrinkage(tables[0], summary["main"]["mean_effect_mu"], results / "figures" / "winners_shrinkage.png")
    plot_splits(splits, results / "figures" / "winners_splits.png")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
