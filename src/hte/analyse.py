"""Phase 4: do programme effects differ between people? Follows docs/analysis_plan.md.

Main question: does the effect of any programme (all 53 arms pooled) against control vary?
Secondary: does the effect of each of the four arms chosen on the training half vary?
Only the DR-learner's calibration slope decides; the other models and 50 new splits are sensitivity checks.

Run: python -m src.hte.analyse
"""

import json

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from src.config import load_config
from src.data.covariates import mean_visits, pre_period_covariates
from src.effects.ate import estimate_effects
from src.effects.multitest import holm
from src.hte.evaluate import blp, characteristics, gates, rate
from src.hte.models import FEATURES, fit_causal_forest, fit_dr_learner, stratified_folds
from src.viz.hte import plot_gates, plot_toc
from src.winners.shrinkage import shrink
from src.winners.validate import half_split

POOLED = "Any programme"


def realised_shares(cohort: np.ndarray, arm: np.ndarray) -> pd.DataFrame:
    """Share of each arm within each cohort, over all participants (the design's assignment odds)."""
    return pd.crosstab(cohort, arm, normalize="index")


def choose_arms(y, arm, cohort, covariates, control: str, excluded: list[str], k: int) -> pd.Series:
    """Top k arms by empirical-Bayes posterior mean, from the Phase 2 main estimator on one sample."""
    fit = estimate_effects(y, arm, cohort, control, x=covariates)
    posterior = shrink(fit.estimate, fit.covariance, interval=False).mean
    return posterior.drop(excluded, errors="ignore").nlargest(k)


def comparison(arm, cohort, shares: pd.DataFrame, control: str, treated: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """People in the comparison, whether each is treated, and their chance of treatment within it."""
    p_control = shares[control].reindex(cohort).to_numpy()
    if treated == POOLED:
        inside, d, e = np.ones(len(arm), bool), arm != control, 1 - p_control
    else:
        p_arm = shares[treated].reindex(cohort).to_numpy()
        inside, d = (arm == control) | (arm == treated), arm == treated
        with np.errstate(invalid="ignore", divide="ignore"):
            e = p_arm / (p_arm + p_control)
    keep = inside & (e > 0) & (e < 1)
    return keep, d.astype(int), e


def evaluate_split(data: dict, train: np.ndarray, names: list[str], cfg: dict, *, full: bool):
    """Fit on `train`, test on everyone else. full=True adds the sensitivity models, groups and curves."""
    h, seed = cfg["hte"], cfg["seed"]
    x, y, cohort, cell = data["x"], data["y"], data["cohort"], data["cell"]
    tests, gate_tables, curves, profiles, predictions, fitted = [], [], [], [], {}, {}
    for name in names:
        keep, d, e = comparison(data["arm"], cohort, data["shares"], cfg["control_arm"], name)
        tr, ev = keep & train, keep & ~train
        fold = stratified_folds(cell[tr], h["cross_fitting_folds"], seed)
        model = fit_dr_learner(x[tr], y[tr], d[tr], e[tr], fold, h["boosting_grid"], seed)
        fitted[name] = model
        scores = {"DR-learner": model.effect(x[ev])}
        if full:
            scores["T-learner"] = model.t_effect(x[ev])
            forest = fit_causal_forest(x[tr], y[tr], d[tr], cohort[tr], fold, model.params["treated"], seed)
            scores["Causal forest"] = forest.effect(x[ev])
            predictions[name] = model.effect(x[~train])
        baseline, dr_scores = model.baseline(x[ev]), model.scores(x[ev], y[ev], d[ev], e[ev])
        for model_name, score in scores.items():
            row = {"comparison": name, "model": model_name, "n_train": int(tr.sum()), "n_evaluation": int(ev.sum()),
                   "n_treated_evaluation": int(d[ev].sum()), "predicted_sd": float(np.std(score)),
                   **blp(y[ev], d[ev], e[ev], cohort[ev], baseline, score)}
            if full:
                table, gap = gates(y[ev], d[ev], e[ev], cohort[ev], baseline, score, h["groups"], seed)
                summary, toc = rate(dr_scores, score, cell[ev], h["rate_bootstrap_draws"], seed)
                row.update(gap | summary)
                gate_tables.append(table.assign(comparison=name, model=model_name))
                curves.append(toc.assign(comparison=name, model=model_name))
                if model_name == "DR-learner":
                    profile = characteristics(pd.DataFrame(x[ev], columns=FEATURES), score, h["groups"], seed)
                    profiles.append(profile.rename_axis("feature").reset_index().assign(comparison=name))
            tests.append(row)
    tests = pd.DataFrame(tests)
    if not full:
        return tests
    return tests, pd.concat(gate_tables), pd.concat(curves), pd.concat(profiles), predictions, fitted


def decide(tests: pd.DataFrame, alpha: float) -> pd.DataFrame:
    """Holm across the chosen arms for the DR-learner; the pooled comparison is a single test."""
    tests = tests.copy()
    tests["slope_p_holm"] = np.nan
    arms = tests[(tests["model"] == "DR-learner") & (tests["comparison"] != POOLED)]
    for _, group in arms.groupby(arms["repeat"] if "repeat" in arms else np.zeros(len(arms))):
        tests.loc[group.index, "slope_p_holm"] = holm(group["slope_p"])
    pooled = tests["comparison"] == POOLED
    tests.loc[pooled, "slope_p_holm"] = tests.loc[pooled, "slope_p"]
    tests["detected"] = (tests["slope"] > 0) & (tests["slope_p_holm"] < alpha)
    tests.loc[tests["model"] != "DR-learner", "detected"] = (tests["slope"] > 0) & (tests["slope_p"] < alpha)
    return tests


def one_repeat(index: int, stream: np.random.SeedSequence, data: dict, cfg: dict) -> pd.DataFrame:
    """The whole planned procedure on a new random half-split: choose arms, tune, fit, test."""
    train = half_split(data["cell"], np.random.default_rng(stream))
    h = cfg["hte"]
    arms = choose_arms(data["y"][train], data["arm"][train], data["cohort"][train], data["covariates"][train],
                       cfg["control_arm"], h["excluded_arms"], h["n_top_arms"])
    tests = evaluate_split(data, train, [POOLED, *arms.index], cfg, full=False)
    return tests.assign(repeat=index)


def load_data(cfg: dict, weeks: tuple[int, int] | None = None) -> tuple[pd.DataFrame, dict, np.ndarray]:
    """People, model inputs and the locked training mask. weeks: outcome window (default weeks 1-4)."""
    people = pd.read_parquet(cfg["paths"]["participants"])
    panel = pd.read_parquet(cfg["paths"]["panel"])
    split = pd.read_parquet(cfg["paths"]["split"]).set_index("participant_id")["split"]
    covariates = pre_period_covariates(people, panel, tuple(cfg["covariates"]["recent_weeks"]))
    features = covariates.assign(cohort_number=people["cohort_number"].to_numpy())[FEATURES]
    arm, cohort = people["arm"].to_numpy(), people["cohort_number"].to_numpy()
    data = {
        "y": mean_visits(people, panel, weeks or tuple(cfg["weeks"]["intervention"])).to_numpy(),
        "x": features.to_numpy(float), "covariates": covariates.to_numpy(float),
        "arm": arm, "cohort": cohort, "cell": pd.MultiIndex.from_arrays([arm, cohort]).factorize()[0],
        "shares": realised_shares(cohort, arm),
    }
    train = split.reindex(people["participant_id"]).eq("train").to_numpy()
    return people, data, train


def main() -> None:
    cfg = load_config()
    h, results, control = cfg["hte"], cfg["paths"]["results"], cfg["control_arm"]
    people, data, train = load_data(cfg)
    arm, cohort = data["arm"], data["cohort"]

    # Arms are chosen with the training half only.
    chosen = choose_arms(data["y"][train], arm[train], cohort[train], data["covariates"][train], control,
                         h["excluded_arms"], h["n_top_arms"])
    names = [POOLED, *chosen.index]
    tests, gate_table, toc, profiles, predictions, fitted = evaluate_split(data, train, names, cfg, full=True)
    tests = decide(tests, cfg["alpha"])

    streams = np.random.SeedSequence([cfg["seed"], 4]).spawn(h["repeated_splits"])
    repeats = Parallel(n_jobs=-1)(delayed(one_repeat)(i, s, data, cfg) for i, s in enumerate(streams))
    repeats = decide(pd.concat(repeats, ignore_index=True), cfg["alpha"])

    tests.to_csv(results / "hte_tests.csv", index=False)
    gate_table.to_csv(results / "hte_gates.csv", index=False)
    toc.to_csv(results / "hte_toc.csv", index=False)
    profiles.to_csv(results / "hte_characteristics.csv", index=False)
    repeats.to_csv(results / "hte_repeated_splits.csv", index=False)
    pd.DataFrame(predictions, index=people.loc[~train, "participant_id"]).to_parquet(
        cfg["paths"]["split"].parent / "hte_predictions.parquet")

    main_model = tests[tests["model"] == "DR-learner"].set_index("comparison")
    pooled_repeats = repeats[repeats["comparison"] == POOLED]
    arm_repeats = repeats[repeats["comparison"] != POOLED]
    summary = {
        "chosen_arms_training_posterior_mean": chosen.to_dict(),
        "heterogeneity_detected": main_model["detected"].to_dict(),
        "dr_learner": main_model.drop(columns=["model"]).to_dict(orient="index"),
        "effect_model_cv_gain_over_constant": {
            name: 1 - min(r["cv_mse"] for r in model.tuning["effect"]) / model.tuning["effect"][0]["cv_mse_constant"]
            for name, model in fitted.items()},
        "tuned_settings": {name: model.params for name, model in fitted.items()},
        "repeated_splits": {
            "splits": int(h["repeated_splits"]),
            "pooled_share_detected": float(pooled_repeats["detected"].mean()),
            "pooled_median_slope": float(pooled_repeats["slope"].median()),
            "pooled_median_p": float(pooled_repeats["slope_p"].median()),
            "arm_tests": int(len(arm_repeats)),
            "arm_share_detected_after_holm": float(arm_repeats["detected"].mean()),
            "arm_share_raw_p_below_alpha_and_positive": float(
                ((arm_repeats["slope_p"] < cfg["alpha"]) & (arm_repeats["slope"] > 0)).mean()),
            "arms_chosen": arm_repeats["comparison"].value_counts().to_dict(),
        },
    }
    (results / "hte_summary.json").write_text(json.dumps(summary, indent=2, default=float) + "\n")
    plot_gates(gate_table[gate_table["model"] == "DR-learner"], main_model, names, results / "figures" / "hte_gates.png")
    plot_toc(toc[toc["model"] == "DR-learner"], main_model, names, results / "figures" / "hte_toc.png")
    print(tests.round(4).to_string())
    print(json.dumps(summary, indent=2, default=float))


if __name__ == "__main__":
    main()
