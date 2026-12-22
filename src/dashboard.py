"""Export the results the dashboard shows into `dashboard/data.js`.

The dashboard is a static page (no server, no build step), so it reads its numbers from one generated file
that sets `window.TRUELIFT`. Every value comes from `results/` or `configs/`; nothing is computed in the
browser except histogram bins, sorting and formatting. A plain `.js` file (rather than `.json`) lets the page
open straight from disk, where browsers block `fetch`.

Run with `python -m src.dashboard` (or `make dashboard`).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from src.config import load_config

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUT = ROOT / "dashboard" / "data.js"

METHODS = {
    "difference_in_means": "Difference in means",
    "cuped": "CUPED",
    "regression": "Regression adjustment",
    "regression_length_weights": "Paper's cohort weights",
    "regression_precision_weights": "Precision weights",
}
MAIN_METHOD = "regression"


def _clean(value, digits: int = 5):
    """Round floats, turn NaN into None and numpy scalars into Python ones, recursively."""
    if isinstance(value, dict):
        return {str(k): _clean(v, digits) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v, digits) for v in value]
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return round(value, digits)
    return value


def _records(frame: pd.DataFrame, columns: dict[str, str]) -> list[dict]:
    """Rename and keep `columns` (source -> short name), as a list of row dicts."""
    return frame[list(columns)].rename(columns=columns).to_dict("records")


def _json(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text())


def build() -> dict:
    """Collect every number the dashboard shows."""
    cfg = load_config()
    audit = _json("audit_summary")
    replication = _json("replication_summary")
    effects_summary = _json("effects_summary")
    winners = _json("winners_summary")
    hte = _json("hte_summary")
    policy = _json("policy_summary")
    longterm = _json("longterm_summary")
    design = _json("design_summary")

    # Effects: every arm under each estimator shown in the explorer.
    effects = pd.read_csv(RESULTS / "effects.csv")
    effect_cols = {"arm": "arm", "estimate": "est", "se": "se", "ci_low": "lo", "ci_high": "hi",
                   "p": "p", "p_bh": "bh", "p_holm": "holm"}
    by_method = {m: _records(effects[effects["method"] == m], effect_cols) for m in METHODS}
    method_summary = {m: {k: effects_summary["methods"][m][k] for k in
                          ("median_se", "significant_raw", "significant_bh", "significant_holm",
                           "top_arm", "top_estimate", "correlation_with_main", "correlation_with_paper")}
                      for m in METHODS}

    # Arms: size and payment per visit.
    sizes = pd.read_csv(RESULTS / "audit_effective_sample.csv").set_index("arm")
    costs = pd.read_csv(ROOT / "configs" / "arm_costs.csv").set_index("arm")
    arms = []
    for name in sorted(by_method[MAIN_METHOD], key=lambda r: r["arm"]):
        arm = name["arm"]
        row = {"arm": arm, "n": int(sizes.loc[arm, "n"]), "n_eff": float(sizes.loc[arm, "n_effective"])}
        if arm in costs.index:
            c = costs.loc[arm]
            row.update(pay_low=float(c["low_per_visit"]), pay_high=float(c["high_per_visit"]),
                       pay_extra_week=float(c["high_extra_per_week"]),
                       pay_note=None if pd.isna(c["note"]) else str(c["note"]))
        arms.append(row)

    # Winner's curse.
    shrink = pd.read_csv(RESULTS / "winners_shrinkage.csv")
    shrink_cols = {"arm": "arm", "raw": "raw", "raw_se": "raw_se", "shrunk": "shrunk", "shrunk_low": "lo",
                   "shrunk_high": "hi", "raw_rank": "raw_rank", "shrunk_rank": "shrunk_rank",
                   "chance_truly_best": "p_best"}
    shrinkage = {a: _records(shrink[shrink["analysis"] == a], shrink_cols) for a in ("main", "paper")}
    winner_keys = ("mean_effect_mu", "spread_tau", "spread_tau_95", "winner", "winner_raw", "winner_shrunk",
                   "winner_shrunk_95", "winner_raw_lift", "winner_shrunk_lift", "winner_after_shrinkage",
                   "chance_winner_is_truly_best")
    winner_summary = {a: {k: winners[a][k] for k in winner_keys} for a in ("main", "paper")}
    for a in ("main", "paper"):
        winner_summary[a]["simulated_overstatement"] = winners[a]["simulation"]["mean_overstatement"]
    split = winners["split_sample"]
    splits = pd.read_csv(RESULTS / "winners_splits.csv")
    split_rows = [[r.winner, r.raw, r.shrunk, r.check, int(r.rank_in_second_half)]
                  for r in splits.itertuples()]

    # Who benefits.
    tests = pd.read_csv(RESULTS / "hte_tests.csv")
    hte_tests = _records(tests, {"comparison": "comparison", "model": "model", "n_evaluation": "n",
                                 "n_treated_evaluation": "n_treated", "ate": "ate", "ate_se": "ate_se",
                                 "slope": "slope", "slope_se": "slope_se", "slope_p": "p",
                                 "slope_p_holm": "p_holm", "detected": "detected",
                                 "top_minus_bottom": "tmb", "top_minus_bottom_se": "tmb_se",
                                 "top_minus_bottom_p": "tmb_p"})
    gates = pd.read_csv(RESULTS / "hte_gates.csv")
    hte_gates = _records(gates, {"comparison": "comparison", "model": "model", "group": "group",
                                 "estimate": "est", "se": "se", "mean_predicted": "pred", "n": "n"})

    # Policies.
    values = pd.read_csv(RESULTS / "policy_values.csv")
    policy_rows = _records(values, {
        "policy": "policy", "cost_scenario": "scenario", "gain_vs_control": "gain",
        "gain_vs_control_low": "gain_lo", "gain_vs_control_high": "gain_hi",
        "gain_vs_best_single": "vs_best", "gain_vs_best_single_low": "vs_best_lo",
        "gain_vs_best_single_high": "vs_best_hi", "spend": "spend",
        "extra_visits_per_dollar": "per_dollar", "extra_visits_per_dollar_low": "per_dollar_lo",
        "extra_visits_per_dollar_high": "per_dollar_hi"})
    policy_summary = {
        "options": policy["options"],
        "best_single_arm": policy["best_single_arm"],
        "main": policy["main_comparison_personalised_minus_best_single"],
        "same_budget": policy["personalised_minus_one_arm_same_budget"],
        "control_mean": policy["control_mean_visits_evaluation"],
        "fallback": {"minus_best_single": policy["post_hoc_constant_fallback"]["minus_best_single"],
                     "assigned": max(policy["post_hoc_constant_fallback"]["option_shares"].items(), key=lambda kv: kv[1])[0],
                     "all_fall_back": all(policy["post_hoc_constant_fallback"]["falls_back_to_constant"].values())},
        "budget_rules": {b: {"one_arm": r["one_arm"], "one_arm_share": r["one_arm_share"]}
                         for b, r in policy["budget_rules"]["high"].items()},
    }

    # Lasting effects.
    lt = pd.read_csv(RESULTS / "longterm_effects.csv")
    longterm_rows = _records(lt, {
        "arm": "arm", "during_estimate": "during", "during_se": "during_se", "during_p": "during_p",
        "after_estimate": "after", "after_se": "after_se", "after_p": "after_p", "after_p_bh": "after_bh",
        "after_long_estimate": "after_long", "after_long_se": "after_long_se", "after_long_p": "after_long_p",
        "after_long_p_bh": "after_long_bh"})
    lt_keys = ("spearman_raw", "mean_effect_during", "mean_effect_after", "mean_effect_after_95",
               "share_of_average_effect_lasting", "winner_raw_after", "winner_raw_after_rank")
    longterm_summary = {w: {k: longterm[w][k] for k in lt_keys} for w in ("weeks_5_8", "weeks_5_14")}
    for w in ("weeks_5_8", "weeks_5_14"):
        longterm_summary[w]["noise_only_spearman_mean"] = longterm[w]["exploratory"]["noise_only_spearman_mean"]
        longterm_summary[w]["share_noise_only_at_least_observed"] = \
            longterm[w]["exploratory"]["share_noise_only_at_least_observed"]
    longterm_summary["counts"] = longterm["significance_counts"]

    data = {
        "meta": {
            "participants": audit["participants"],
            "arms": audit["arms"],
            "cohorts": audit["cohorts"],
            "control_mean": replication["control_mean_visits"],
            "median_n_treated_arm": audit["median_n_treated_arm"],
            "median_effective_n_treated_arm": audit["median_effective_n_treated_arm"],
            "received_arm_differs": audit["received_arm_differs_from_intended"],
            "paper_share_significant": replication["share_significant"],
            "paper_effect_range_relative": replication["significant_effect_range_relative"],
            "paper_top_arm": replication["top_arm"],
            "replication_correlation": replication["tables"]["ED6_visits_weeks_1_4"]["correlation"],
            "replication_largest_gap": replication["tables"]["ED6_visits_weeks_1_4"]["largest_gap_estimate"],
            "detectable_gap_one_arm": design["detectable_gap_between_halves_one_arm"],
            "alpha": cfg["alpha"],
            "seed": cfg["seed"],
        },
        "methods": METHODS,
        "main_method": MAIN_METHOD,
        "effects": by_method,
        "method_summary": method_summary,
        "variance_reduction": {"median": effects_summary["median_variance_reduction"],
                               "range": effects_summary["variance_reduction_range"]},
        "arms": arms,
        "shrinkage": shrinkage,
        "winners": winner_summary,
        "split_summary": {k: split[k] for k in (
            "splits", "mean_first_half_estimate", "mean_shrunk_estimate", "mean_second_half_estimate",
            "overstatement_raw", "overstatement_shrunk", "overstatement_relative_to_second_half",
            "reduction_in_absolute_bias", "reduction_in_mse", "coverage_winner", "same_winner_in_both_halves",
            "median_rank_of_winner_in_second_half", "most_common_winners")},
        "splits": split_rows,
        "hte": {"tests": hte_tests, "gates": hte_gates,
                "repeated": {k: hte["repeated_splits"][k] for k in
                             ("splits", "pooled_share_detected", "arm_tests", "arm_share_detected_after_holm")},
                "chosen_arms": hte["chosen_arms_training_posterior_mean"]},
        "policy": {"values": policy_rows, "summary": policy_summary},
        "longterm": {"effects": longterm_rows, "summary": longterm_summary},
    }
    return _clean(data)


def main() -> None:
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    OUT.write_text("// Generated by `python -m src.dashboard` from results/. Do not edit by hand.\n"
                   f"window.TRUELIFT = {text};\n")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
