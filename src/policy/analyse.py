"""Phase 5: personalised policy within a budget. Follows docs/analysis_plan.md.

Options are placebo control plus the four arms chosen on the training half (as in Phase 4). Policies are
built from training-half predictions only and valued on the evaluation half with doubly robust
(main) and IPW estimates, using realised assignment shares within cohort.

Run: python -m src.policy.analyse
"""

import json

import numpy as np
import pandas as pd

from src.config import load_config
from src.hte.analyse import choose_arms, comparison, load_data
from src.hte.models import cv_gain_over_constant, fit_dr_learner, stratified_folds, with_constant_fallback
from src.policy.evaluate import bootstrap_means, contributions, per_person
from src.policy.learn import (assign_with_price, everyone, mixed, one_hot, personalised, predicted_spend,
                              random_arms, uniform_within_budget, within_budget)
from src.viz.policy import plot_policies

CONTROL_LABEL = "Control for everyone"
# Post hoc (logged in docs/analysis_plan.md): effect models that do not beat a constant in training
# cross-validation predict their training average effect for everyone.
FALLBACK_LABEL = "Personalised, constant fallback (post hoc)"


def fit_arm_models(data: dict, train: np.ndarray, arms: list[str], cfg: dict) -> dict:
    """The Phase 4 DR-learner for each arm against control, refitted on the training half (same seed, same fit)."""
    h, models = cfg["hte"], {}
    for name in arms:
        keep, d, e = comparison(data["arm"], data["cohort"], data["shares"], cfg["control_arm"], name)
        tr = keep & train
        if not np.all(keep[data["arm"] == cfg["control_arm"]]):
            raise ValueError(f"{name} did not run in every cohort, so its control model would differ")
        fold = stratified_folds(data["cell"][tr], h["cross_fitting_folds"], cfg["seed"])
        models[name] = fit_dr_learner(data["x"][tr], data["y"][tr], d[tr], e[tr], fold, h["boosting_grid"], cfg["seed"])
    return models


def predictions(models: dict, arms: list[str], x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Predicted effect (control = 0) and predicted weekly visits for every option, n x options."""
    effect = np.column_stack([np.zeros(len(x))] + [models[a].effect(x) for a in arms])
    visits = np.column_stack([models[arms[0]].baseline(x)] + [models[a].treated_model.predict(x) for a in arms])
    return effect, visits


def cost_rates(options: list[str], scenario: dict, weeks: int) -> tuple[np.ndarray, np.ndarray]:
    """Dollars per visit and flat dollars per person for each option under a cost scenario.

    Weekly extras (e.g. schedule bonuses) count in full at the high bound and not at all at the low bound.
    flat_per_person replaces an arm's per-visit cost with a fixed cost per person (Table S6).
    """
    table = pd.read_csv(scenario["file"]).set_index("arm")
    rate = table.loc[options, f"{scenario['bound']}_per_visit"].to_numpy(float).copy()
    extra = table.loc[options, "high_extra_per_week"].to_numpy(float)
    flat = weeks * extra if scenario["bound"] == "high" else np.zeros(len(options))
    flat = flat.copy()
    for arm, dollars in scenario.get("flat_per_person", {}).items():
        rate[options.index(arm)], flat[options.index(arm)] = 0.0, dollars
    return rate, flat


def build_policies(effect_tr, visits_tr, effect_ev, visits_ev, posterior: np.ndarray, rate, flat, weeks: int,
                   budgets: list[float], best: int, arms: list[str]) -> tuple[dict, dict]:
    """All planned policies, plus the exploratory one-arm-within-budget baseline, as eval-half matrices."""
    n, options = effect_ev.shape
    cost_tr, cost_ev = weeks * visits_tr * rate + flat, weeks * visits_ev * rate + flat
    policies = {
        CONTROL_LABEL: everyone(0, n, options),
        "Random arm": random_arms(n, options),
        "Best single arm": everyone(best, n, options),
        "Personalised": personalised(effect_ev),
    }
    for k, arm in enumerate(arms, start=1):  # exploratory: each arm for everyone
        policies[f"Everyone: {arm}"] = everyone(k, n, options)
    meta = {}
    mean_cost = cost_tr.mean(axis=0)[1:]
    for budget in budgets:
        _, price = within_budget(effect_tr, cost_tr, budget)
        choice_tr = assign_with_price(effect_tr, cost_tr, price)
        policies[f"Personalised within ${budget:.2f}"] = one_hot(assign_with_price(effect_ev, cost_ev, price), options)
        option, share = uniform_within_budget(posterior, mean_cost, budget)
        policies[f"One arm within ${budget:.2f}"] = mixed(option, share, n, options)
        meta[budget] = {"price": price, "predicted_spend_training": predicted_spend(cost_tr, choice_tr),
                        "one_arm_option": option, "one_arm_share": share}
    return policies, meta


def summarise(point: np.ndarray, draws: np.ndarray, names: list[str], weeks: int) -> pd.DataFrame:
    """Values, gains and spend with 95% percentile intervals. Columns come in blocks of three per policy."""
    def block(matrix, i):
        return matrix[..., 3 * i], matrix[..., 3 * i + 1], matrix[..., 3 * i + 2]

    control, best = names.index(CONTROL_LABEL), names.index("Best single arm")
    rows = []
    for i, name in enumerate(names):
        stats = {}
        for label, source in (("point", point), ("draws", draws)):
            dr, ipw, spend = block(source, i)
            dr0, ipw0, _ = block(source, control)
            drb, ipwb, _ = block(source, best)
            gain = dr - dr0
            with np.errstate(divide="ignore", invalid="ignore"):
                per_dollar = np.where(spend > 0, weeks * gain / spend, np.nan)
            stats[label] = {"value": dr, "value_ipw": ipw, "gain_vs_control": gain, "gain_vs_control_ipw": ipw - ipw0,
                            "gain_vs_best_single": dr - drb, "gain_vs_best_single_ipw": ipw - ipwb,
                            "spend": spend, "extra_visits_per_dollar": per_dollar}
        row = {"policy": name}
        for key, value in stats["point"].items():
            row[key] = float(value)
            draws_ = stats["draws"][key]
            ok = np.isfinite(draws_)
            row[f"{key}_low"] = float(np.percentile(draws_[ok], 2.5)) if ok.any() else np.nan
            row[f"{key}_high"] = float(np.percentile(draws_[ok], 97.5)) if ok.any() else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    cfg = load_config()
    h, pol, results, control = cfg["hte"], cfg["policy"], cfg["paths"]["results"], cfg["control_arm"]
    people, data, train = load_data(cfg)
    weeks = cfg["weeks"]["intervention"][1] - cfg["weeks"]["intervention"][0] + 1
    ev = ~train

    # Arms and models from the training half only.
    chosen = choose_arms(data["y"][train], data["arm"][train], data["cohort"][train], data["covariates"][train],
                         control, h["excluded_arms"], h["n_top_arms"])
    arms = chosen.index.tolist()
    options = [control, *arms]
    best = 1 + int(np.argmax(chosen.to_numpy()))
    models = fit_arm_models(data, train, arms, cfg)
    effect_tr, visits_tr = predictions(models, arms, data["x"][train])
    effect_ev, visits_ev = predictions(models, arms, data["x"][ev])
    fallback = {name: with_constant_fallback(model) for name, model in models.items()}
    effect_ev_fallback, _ = predictions(fallback, arms, data["x"][ev])
    fallback_policy = personalised(effect_ev_fallback)

    # Evaluation half: what each person received, and the chance of each option in their cohort.
    received = pd.Series(data["arm"][ev]).map({name: k for k, name in enumerate(options)}).fillna(-1).astype(int).to_numpy()
    propensity = data["shares"][options].reindex(data["cohort"][ev]).to_numpy()
    y_ev = data["y"][ev]
    g_dr = contributions(y_ev, received, propensity, visits_ev)
    g_ipw = contributions(y_ev, received, propensity)

    cost_file = cfg["paths"]["results"].parent / "configs" / "arm_costs.csv"
    scenarios = {
        "high": {"file": cost_file, "bound": "high"},
        "low": {"file": cost_file, "bound": "low"},
        "table_s6": {"file": cost_file, "bound": pol["cost_bound"],
                     "flat_per_person": pol["table_s6_cost_per_person"]},
    }
    columns, layout, meta, assignment = [], [], {}, []
    for scenario, spec in scenarios.items():
        rate, flat = cost_rates(options, spec, weeks)
        policies, meta[scenario] = build_policies(effect_tr, visits_tr, effect_ev, visits_ev, chosen.to_numpy(),
                                                  rate, flat, weeks, pol["budget_grid"], best, arms)
        policies[FALLBACK_LABEL] = fallback_policy
        for name, policy in policies.items():
            spend_terms = weeks * per_person(policy * rate, g_dr) + policy @ flat
            columns += [per_person(policy, g_dr), per_person(policy, g_ipw), spend_terms]
            layout.append((scenario, name))
            assignment.append({"scenario": scenario, "policy": name,
                               **{option: float(share) for option, share in zip(options, policy.mean(axis=0))}})
    columns = np.column_stack(columns)
    draws = bootstrap_means(columns, data["cell"][ev], pol["bootstrap_draws"], cfg["seed"])
    point = columns.mean(axis=0)

    tables = []
    for scenario in scenarios:
        index = [i for i, (s, _) in enumerate(layout) if s == scenario]
        cols = np.concatenate([[3 * i, 3 * i + 1, 3 * i + 2] for i in index])
        tables.append(summarise(point[cols], draws[:, cols], [layout[i][1] for i in index], weeks).assign(cost_scenario=scenario))
    values = pd.concat(tables, ignore_index=True)
    values.to_csv(results / "policy_values.csv", index=False)
    pd.DataFrame(assignment).to_csv(results / "policy_assignments.csv", index=False)

    # Exploratory: personalised against one arm at the same budget (doubly robust values, main costs).
    same_budget = {}
    for budget in pol["budget_grid"]:
        i = layout.index(("high", f"Personalised within ${budget:.2f}"))
        j = layout.index(("high", f"One arm within ${budget:.2f}"))
        gap = draws[:, 3 * i] - draws[:, 3 * j]
        same_budget[f"{budget:.2f}"] = {"estimate": float(point[3 * i] - point[3 * j]),
                                        "ci_95": [float(np.percentile(gap, 2.5)), float(np.percentile(gap, 97.5))]}

    main_table = values[values["cost_scenario"] == "high"].set_index("policy")
    headline = main_table.loc["Personalised"]
    summary = {
        "options": options,
        "best_single_arm": options[best],
        "training_posterior_means": chosen.to_dict(),
        "main_comparison_personalised_minus_best_single": {
            "estimate": headline["gain_vs_best_single"],
            "ci_95": [headline["gain_vs_best_single_low"], headline["gain_vs_best_single_high"]],
            "gain_claimed": bool(headline["gain_vs_best_single_low"] > 0),
            "ipw_estimate": headline["gain_vs_best_single_ipw"],
            "ipw_ci_95": [headline["gain_vs_best_single_ipw_low"], headline["gain_vs_best_single_ipw_high"]],
        },
        "personalised_minus_one_arm_same_budget": same_budget,
        "post_hoc_constant_fallback": {
            "cv_gain_over_constant": {name: cv_gain_over_constant(model) for name, model in models.items()},
            "falls_back_to_constant": {name: bool(model.constant) for name, model in fallback.items()},
            "training_average_effect": {name: model.effect_mean for name, model in models.items()},
            "option_shares": {option: float(share) for option, share in zip(options, fallback_policy.mean(axis=0))},
            "minus_best_single": {
                "estimate": main_table.loc[FALLBACK_LABEL, "gain_vs_best_single"],
                "ci_95": [main_table.loc[FALLBACK_LABEL, "gain_vs_best_single_low"],
                          main_table.loc[FALLBACK_LABEL, "gain_vs_best_single_high"]],
                "ipw_estimate": main_table.loc[FALLBACK_LABEL, "gain_vs_best_single_ipw"],
                "ipw_ci_95": [main_table.loc[FALLBACK_LABEL, "gain_vs_best_single_ipw_low"],
                              main_table.loc[FALLBACK_LABEL, "gain_vs_best_single_ipw_high"]],
            },
        },
        "control_mean_visits_evaluation": float(main_table.loc[CONTROL_LABEL, "value"]),
        "budget_rules": {scenario: {f"{b:.2f}": {**m, "one_arm": options[m["one_arm_option"]]}
                                    for b, m in rule.items()} for scenario, rule in meta.items()},
        "evaluation_n": int(ev.sum()),
        "bootstrap_draws": int(pol["bootstrap_draws"]),
    }
    (results / "policy_summary.json").write_text(json.dumps(summary, indent=2, default=float) + "\n")
    plot_policies(main_table, pol["budget_grid"], options[best], results / "figures" / "policy_values.png")
    pd.set_option("display.width", 250)
    print(values[["cost_scenario", "policy", "value", "gain_vs_control", "gain_vs_control_low", "gain_vs_control_high",
                  "gain_vs_best_single", "gain_vs_best_single_low", "gain_vs_best_single_high", "spend",
                  "extra_visits_per_dollar", "extra_visits_per_dollar_low", "extra_visits_per_dollar_high"]].round(3).to_string())
    print(json.dumps(summary, indent=2, default=float))


if __name__ == "__main__":
    main()
