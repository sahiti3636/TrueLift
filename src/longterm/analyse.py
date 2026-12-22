"""Phase 6: do effects last after incentives stop? Follows docs/analysis_plan.md.

1. Effects of all 53 arms after the programme (weeks 5-8 main, 5-14), with the Phase 2 main estimator.
2. Rank correlation of effects during and after, and the correlation of *true* effects from a joint
   empirical-Bayes model.
3. Whether the weeks 1-4 winner is still the best arm afterwards, after shrinkage.
4. Exploratory: Phase 5 repeated with weeks 5-8 as the outcome.

Run: python -m src.longterm.analyse
"""

import json

import numpy as np
import pandas as pd
from scipy import stats

from src.config import load_config
from src.effects.ate import estimate_effects
from src.effects.multitest import benjamini_hochberg, holm
from src.hte.analyse import choose_arms, load_data
from src.longterm.decay import joint_covariance, shrink_jointly
from src.policy.analyse import cost_rates, fit_arm_models, predictions
from src.policy.evaluate import bootstrap_means, contributions, per_person
from src.policy.learn import everyone, personalised, random_arms
from src.viz.longterm import plot_during_after
from src.winners.shrinkage import shrink


def window_label(weeks) -> str:
    return f"weeks {weeks[0]}-{weeks[1]}"


def arm_table(estimate: pd.Series, covariance: pd.DataFrame, alpha: float) -> pd.DataFrame:
    se = np.sqrt(np.diag(covariance))
    table = pd.DataFrame({"estimate": estimate, "se": se, "p": 2 * stats.norm.sf(np.abs(estimate / se))})
    table["p_bh"], table["p_holm"] = benjamini_hochberg(table["p"]), holm(table["p"])
    table["significant"] = table["p"] < alpha
    return table


def chance_best(mean: np.ndarray, covariance: np.ndarray, draws: int, seed: int) -> np.ndarray:
    sample = np.random.default_rng(seed).multivariate_normal(mean, covariance, size=draws, method="cholesky")
    return np.bincount(sample.argmax(axis=1), minlength=len(mean)) / draws


def noise_only_correlation(during, covariance: pd.DataFrame, mu, tau_during: float, draws: int, seed: int) -> np.ndarray:
    """Raw rank correlations we would see if arms had no true differences after the programme.

    True effects during are drawn from the fitted model; true effects after are all equal; estimation errors
    have the full covariance, including the correlation that shared people create between periods.
    """
    k = len(during)
    factor = np.linalg.cholesky(covariance.to_numpy())
    rng = np.random.default_rng(seed)
    out = np.empty(draws)
    for i in range(draws):
        truth = np.concatenate([mu[0] + rng.normal(0, tau_during, k), np.full(k, mu[1])])
        estimate = truth + factor @ rng.standard_normal(2 * k)
        out[i] = stats.spearmanr(estimate[:k], estimate[k:]).statistic
    return out


def compare_periods(during: pd.Series, after: pd.Series, covariance: pd.DataFrame, winner: str, cfg: dict) -> tuple[dict, pd.DataFrame]:
    """Raw and true-effect correlation, and how the weeks 1-4 winner does afterwards."""
    k = len(during)
    joint = shrink_jointly(during, after, covariance)
    after_cov = joint.covariance[k:, k:]
    best_after = chance_best(joint.after.to_numpy(), after_cov, cfg["winners"]["simulations"], cfg["seed"])

    def block(rows: slice, index):
        return covariance.iloc[rows, rows].set_axis(index, axis=0).set_axis(index, axis=1)

    # Each period shrunk on its own (no assumption about how the periods are related)
    alone = shrink(after, block(slice(k, None), after.index))
    alone_during = shrink(during, block(slice(None, k), during.index), interval=False)
    v = covariance.to_numpy()
    error_corr = np.diag(v[:k, k:]) / np.sqrt(np.diag(v[:k, :k]) * np.diag(v[k:, k:]))
    null = noise_only_correlation(during, covariance, joint.mu, joint.tau[0], 4000, cfg["seed"])
    spearman = float(stats.spearmanr(during, after).statistic)
    table = pd.DataFrame({
        "shrunk_during": joint.during, "shrunk_after": joint.after,
        "shrunk_after_sd": np.sqrt(np.diag(after_cov)), "shrunk_after_alone": alone.mean,
        "shrunk_after_alone_sd": alone.sd, "shrunk_during_alone": alone_during.mean,
        "chance_best_after": pd.Series(best_after, index=after.index),
    })
    rank_after = joint.after.rank(ascending=False)
    summary = {
        "spearman_raw": spearman,
        "pearson_raw": float(np.corrcoef(during, after)[0, 1]),
        "true_effect_correlation_rho": joint.rho,
        "rho_95": list(joint.rho_interval),
        "rho_at_boundary": bool(abs(joint.rho) > 0.99),
        "mean_effect_during": float(joint.mu[0]), "mean_effect_after": float(joint.mu[1]),
        "mean_effect_after_95": [float(joint.mu[1] - 1.96 * joint.mu_se[1]), float(joint.mu[1] + 1.96 * joint.mu_se[1])],
        "spread_during_tau": float(joint.tau[0]), "spread_after_tau": float(joint.tau[1]),
        "share_of_average_effect_lasting": float(joint.mu[1] / joint.mu[0]),
        # Expected extra effect afterwards for an arm whose true effect during is 0.1 above average
        "after_per_0_1_extra_during": float(0.1 * joint.rho * joint.tau[1] / joint.tau[0]),
        "winner_during": winner,
        "winner_raw_after": float(after[winner]), "winner_raw_after_rank": int(after.rank(ascending=False)[winner]),
        "winner_shrunk_after": float(joint.after[winner]),
        "winner_shrunk_after_95": [float(joint.after[winner] - 1.96 * table.loc[winner, "shrunk_after_sd"]),
                                   float(joint.after[winner] + 1.96 * table.loc[winner, "shrunk_after_sd"])],
        "winner_shrunk_after_rank": int(rank_after[winner]),
        "winner_chance_best_after": float(table.loc[winner, "chance_best_after"]),
        "best_after_shrunk": joint.after.idxmax(),
        "best_after_shrunk_value": float(joint.after.max()),
        "best_after_chance_best": float(table["chance_best_after"].max()),
        "top_five_after_shrunk": joint.after.nlargest(5).index.tolist(),
        "best_after_independent_model": alone.mean.idxmax(),
        # Exploratory checks, added after seeing that rho sits at its boundary
        "exploratory": {
            "error_correlation_same_arm_median": float(np.median(error_corr)),
            "error_correlation_same_arm_range": [float(error_corr.min()), float(error_corr.max())],
            "spread_after_alone_tau": alone.tau, "spread_after_alone_tau_95": list(alone.tau_interval),
            "winner_after_alone": float(alone.mean[winner]),
            "winner_after_alone_rank": int(alone.mean.rank(ascending=False)[winner]),
            "noise_only_spearman_mean": float(null.mean()),
            "noise_only_spearman_95th_percentile": float(np.percentile(null, 95)),
            "share_noise_only_at_least_observed": float((null >= spearman).mean()),
        },
    }
    return summary, table


def post_period_policies(cfg: dict) -> tuple[pd.DataFrame, dict]:
    """Exploratory: Phase 5 options and policies, valued on weeks 5-8.

    Spend is incentives paid in weeks 1-4 (nothing is paid afterwards), estimated as in Phase 5.
    """
    pol, h, control = cfg["policy"], cfg["hte"], cfg["control_arm"]
    weeks_after = tuple(cfg["weeks"]["post_short"])
    people, during, train = load_data(cfg)
    _, after, _ = load_data(cfg, weeks=weeks_after)
    ev = ~train
    n_weeks_during = cfg["weeks"]["intervention"][1] - cfg["weeks"]["intervention"][0] + 1
    n_weeks_after = weeks_after[1] - weeks_after[0] + 1

    chosen = choose_arms(during["y"][train], during["arm"][train], during["cohort"][train],
                         during["covariates"][train], control, h["excluded_arms"], h["n_top_arms"])
    arms = chosen.index.tolist()
    options = [control, *arms]
    # The best of the same four arms for weeks 5-8, judged on the training half only
    fit = estimate_effects(after["y"][train], after["arm"][train], after["cohort"][train], control,
                           x=after["covariates"][train])
    posterior_after = shrink(fit.estimate, fit.covariance, interval=False).mean[arms]
    best_during, best_after = 1 + int(np.argmax(chosen.to_numpy())), 1 + int(np.argmax(posterior_after.to_numpy()))

    models_during = fit_arm_models(during, train, arms, cfg)
    models_after = fit_arm_models(after, train, arms, cfg)
    effect_during, visits_during = predictions(models_during, arms, during["x"][ev])
    effect_after, visits_after = predictions(models_after, arms, after["x"][ev])

    received = pd.Series(during["arm"][ev]).map({name: k for k, name in enumerate(options)}).fillna(-1).astype(int).to_numpy()
    propensity = during["shares"][options].reindex(during["cohort"][ev]).to_numpy()
    g_after = contributions(after["y"][ev], received, propensity, visits_after)
    g_during = contributions(during["y"][ev], received, propensity, visits_during)
    cost_file = cfg["paths"]["results"].parent / "configs" / "arm_costs.csv"
    rate, flat = cost_rates(options, {"file": cost_file, "bound": pol["cost_bound"]}, n_weeks_during)

    n, k = len(received), len(options)
    policies = {
        "Control for everyone": everyone(0, n, k),
        "Random arm": random_arms(n, k),
        f"Best single arm for weeks 1-4 ({options[best_during]})": everyone(best_during, n, k),
        f"Best single arm for weeks 5-8 ({options[best_after]})": everyone(best_after, n, k),
        "Personalised for weeks 1-4": personalised(effect_during),
        "Personalised for weeks 5-8": personalised(effect_after),
        **{f"Everyone: {arm}": everyone(j, n, k) for j, arm in enumerate(arms, start=1)},
    }
    names = list(policies)
    columns = []
    for policy in policies.values():
        columns += [per_person(policy, g_after), n_weeks_during * per_person(policy * rate, g_during) + policy @ flat]
    columns = np.column_stack(columns)
    draws = bootstrap_means(columns, during["cell"][ev], pol["bootstrap_draws"], cfg["seed"])
    point = columns.mean(axis=0)

    def interval(values):
        return float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))

    rows = []
    base = names.index("Control for everyone")
    reference = names.index(f"Best single arm for weeks 5-8 ({options[best_after]})")
    for i, name in enumerate(names):
        gain = point[2 * i] - point[2 * base]
        gain_draws = draws[:, 2 * i] - draws[:, 2 * base]
        versus = draws[:, 2 * i] - draws[:, 2 * reference]
        spend, spend_draws = point[2 * i + 1], draws[:, 2 * i + 1]
        with np.errstate(divide="ignore", invalid="ignore"):
            per_dollar = n_weeks_after * gain / spend if spend > 0 else np.nan
            per_dollar_draws = n_weeks_after * gain_draws / spend_draws
        row = {"policy": name, "value_after": point[2 * i], "gain_after": gain,
               "gain_after_low": interval(gain_draws)[0], "gain_after_high": interval(gain_draws)[1],
               "gain_vs_best_single_after": point[2 * i] - point[2 * reference],
               "gain_vs_best_single_after_low": interval(versus)[0], "gain_vs_best_single_after_high": interval(versus)[1],
               "spend_weeks_1_4": spend, "lasting_visits_per_dollar": per_dollar}
        if spend > 0:
            row["lasting_visits_per_dollar_low"], row["lasting_visits_per_dollar_high"] = interval(per_dollar_draws)
        rows.append(row)
    table = pd.DataFrame(rows)
    summary = {
        "options": options, "best_single_during": options[best_during], "best_single_after": options[best_after],
        "training_posterior_after": posterior_after.to_dict(),
        "personalised_same_choice_share": float((effect_during.argmax(axis=1) == effect_after.argmax(axis=1)).mean()),
        "personalised_after_choice_shares": dict(zip(options, personalised(effect_after).mean(axis=0).tolist())),
    }
    return table, summary


def main() -> None:
    cfg = load_config()
    results, control, alpha = cfg["paths"]["results"], cfg["control_arm"], cfg["alpha"]
    people, data, _ = load_data(cfg)
    windows = {"during": tuple(cfg["weeks"]["intervention"]), "after": tuple(cfg["weeks"]["post_short"]),
               "after_long": tuple(cfg["weeks"]["post_long"])}
    outcomes = {name: load_data(cfg, weeks=weeks)[1]["y"] for name, weeks in windows.items()}
    args = (data["arm"], data["cohort"], control, data["covariates"])

    during, after, cov = joint_covariance(outcomes["during"], outcomes["after"], *args)
    _, after_long, cov_long = joint_covariance(outcomes["during"], outcomes["after_long"], *args)
    k = len(during)
    winner = during.idxmax()

    tables, counts = [], {}
    for name, estimate, covariance in [("during", during, cov.iloc[:k, :k]), ("after", after, cov.iloc[k:, k:]),
                                       ("after_long", after_long, cov_long.iloc[k:, k:])]:
        table = arm_table(estimate, covariance.set_axis(estimate.index, axis=0).set_axis(estimate.index, axis=1), alpha)
        tables.append(table.add_prefix(f"{name}_"))
        counts[window_label(windows[name])] = {
            "p_below_alpha": int(table["significant"].sum()),
            "positive_and_p_below_alpha": int((table["significant"] & (table["estimate"] > 0)).sum()),
            "pass_bh": int((table["p_bh"] < alpha).sum()), "pass_holm": int((table["p_holm"] < alpha).sum()),
            "negative_estimates": int((table["estimate"] < 0).sum()),
            # Smallest effect a typical arm detects with 80% power at two-sided alpha (normal approximation)
            "detectable_effect_80_power_median_arm": float(
                (stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(0.8)) * table["se"].median())}

    main_summary, main_table = compare_periods(during, after, cov, winner, cfg)
    long_summary, long_table = compare_periods(during, after_long, cov_long, winner, cfg)
    effects = pd.concat(tables + [main_table.add_suffix("_weeks_5_8"), long_table.add_suffix("_weeks_5_14")], axis=1)
    effects.rename_axis("arm").to_csv(results / "longterm_effects.csv")

    policy_table, policy_summary = post_period_policies(cfg)
    policy_table.to_csv(results / "longterm_policies.csv", index=False)

    summary = {"significance_counts": counts, "weeks_5_8": main_summary, "weeks_5_14": long_summary,
               "policies_weeks_5_8_exploratory": policy_summary}
    (results / "longterm_summary.json").write_text(json.dumps(summary, indent=2, default=float) + "\n")
    plot_during_after(effects, winner, main_summary, results / "figures" / "longterm_scatter.png")
    pd.set_option("display.width", 250)
    print(policy_table.round(3).to_string())
    print(json.dumps(summary, indent=2, default=float))


if __name__ == "__main__":
    main()
