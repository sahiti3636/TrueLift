"""Phase 4 models: how the effect of a programme varies with pre-treatment features.

Every comparison is binary: treated (one arm, or any programme) against placebo control. The chance of
being treated depends only on cohort and is known from the design, so the models never estimate it,
except the causal forest, which is a sensitivity check.

DR-learner (main model), Kennedy (2023):
    1. Fit outcome models mu0(x), mu1(x) on four folds, predict on the fifth (cross-fitting).
    2. Pseudo-outcome  phi = mu1 - mu0 + d (y - mu1) / e - (1 - d) (y - mu0) / (1 - e).
       With known e its average given x is the true effect at x, whatever the outcome models.
    3. Regress phi on x. The fitted function is the predicted effect.
T-learner: mu1(x) - mu0(x), each fitted on the whole training half.

Constant fallback (post hoc, Phase 5 sensitivity only): when the effect model's best cross-validated error is no
better than predicting the training mean, `with_constant_fallback` makes the model predict that mean for everyone.
The smallest boosting setting in the grid (100 trees at learning rate 0.03) cannot get close to a constant, so
without this the model always spreads its predictions, even when the spread is noise.
"""

from dataclasses import dataclass, replace
from itertools import product

import numpy as np
from lightgbm import LGBMRegressor

FEATURES = ["recent_visits", "history_visits", "no_history", "n_pre_weeks", "new_member", "age", "female",
            "cohort_number"]


def stratified_folds(cell: np.ndarray, k: int, seed: int) -> np.ndarray:
    """Fold 0..k-1 for each person, spread evenly within every cell (arm x cohort).

    Each cell starts at a random fold, so leftover people do not pile up in fold 0.
    """
    cell = np.unique(np.asarray(cell), return_inverse=True)[1]
    rng = np.random.default_rng(seed)
    order = np.lexsort((rng.random(len(cell)), cell))
    sorted_cells = cell[order]
    position = np.arange(len(cell)) - np.searchsorted(sorted_cells, sorted_cells, side="left")
    start = rng.integers(0, k, cell.max() + 1)
    fold = np.empty(len(cell), int)
    fold[order] = (position + start[sorted_cells]) % k
    return fold


def make_model(params: dict, seed: int) -> LGBMRegressor:
    return LGBMRegressor(
        learning_rate=params["learning_rate"], n_estimators=params["n_estimators"],
        num_leaves=params["num_leaves"], min_child_samples=params["min_child_samples"],
        subsample=0.8, subsample_freq=1, reg_lambda=1.0,
        random_state=seed, n_jobs=1, deterministic=True, force_row_wise=True, verbose=-1,
    )


def tune(x: np.ndarray, y: np.ndarray, fold: np.ndarray, grid: dict, seed: int) -> tuple[dict, list[dict]]:
    """Pick gradient-boosting settings by cross-validated mean squared error.

    Returns the chosen settings and one row per candidate, including the error of predicting the mean.
    """
    folds = np.unique(fold)
    trees = sorted(grid["n_estimators"])
    constant = np.mean([np.mean((y[fold == f] - y[fold != f].mean()) ** 2) for f in folds])
    rows = []
    for leaves, child in product(grid["num_leaves"], grid["min_child_samples"]):
        params = {"learning_rate": grid["learning_rate"], "num_leaves": leaves, "min_child_samples": child,
                  "n_estimators": trees[-1]}
        errors = np.zeros((len(folds), len(trees)))
        for i, f in enumerate(folds):
            model = make_model(params, seed).fit(x[fold != f], y[fold != f])
            for j, n in enumerate(trees):
                errors[i, j] = np.mean((y[fold == f] - model.predict(x[fold == f], num_iteration=n)) ** 2)
        for j, n in enumerate(trees):
            rows.append({**params, "n_estimators": n, "cv_mse": float(errors[:, j].mean()),
                         "cv_mse_constant": float(constant)})
    best = min(rows, key=lambda row: row["cv_mse"])
    return {key: best[key] for key in ("learning_rate", "num_leaves", "min_child_samples", "n_estimators")}, rows


def pseudo_outcome(y, d, e, mu0, mu1) -> np.ndarray:
    """Doubly robust score: unbiased for the effect at x when e is the true chance of treatment."""
    return mu1 - mu0 + d * (y - mu1) / e - (1 - d) * (y - mu0) / (1 - e)


@dataclass
class CateModel:
    """A fitted comparison. Outcome models use the whole training half; the effect model uses
    cross-fitted pseudo-outcomes."""

    control_model: LGBMRegressor
    treated_model: LGBMRegressor
    effect_model: LGBMRegressor
    params: dict
    tuning: dict
    effect_mean: float = 0.0   # mean training pseudo-outcome: the training estimate of the average effect
    constant: bool = False     # True: predict effect_mean for everyone (see with_constant_fallback)

    def effect(self, x) -> np.ndarray:
        """DR-learner prediction of each person's effect."""
        if self.constant:
            return np.full(len(x), self.effect_mean)
        return self.effect_model.predict(x)

    def t_effect(self, x) -> np.ndarray:
        """T-learner prediction: difference of the two outcome models."""
        return self.treated_model.predict(x) - self.control_model.predict(x)

    def baseline(self, x) -> np.ndarray:
        """Predicted visits without treatment."""
        return self.control_model.predict(x)

    def scores(self, x, y, d, e) -> np.ndarray:
        """Doubly robust scores for new people, using outcome models fitted on the training half."""
        return pseudo_outcome(y, d, e, self.control_model.predict(x), self.treated_model.predict(x))


def fit_dr_learner(x, y, d, e, fold, grid: dict, seed: int, params: dict | None = None) -> CateModel:
    """Fit outcome and effect models on one training sample.

    params: settings for the "control", "treated" and "effect" models. Tuned on this sample if None.
    """
    x, y, d, e = np.asarray(x, float), np.asarray(y, float), np.asarray(d, int), np.asarray(e, float)
    if not np.all((e > 0) & (e < 1)):
        raise ValueError("every person needs a chance of treatment strictly between 0 and 1")
    tuning = {}
    if params is None:
        params = {}
        for name, group in (("control", d == 0), ("treated", d == 1)):
            params[name], tuning[name] = tune(x[group], y[group], fold[group], grid, seed)

    mu0, mu1 = np.empty(len(y)), np.empty(len(y))
    for f in np.unique(fold):
        train, test = fold != f, fold == f
        mu0[test] = make_model(params["control"], seed).fit(x[train & (d == 0)], y[train & (d == 0)]).predict(x[test])
        mu1[test] = make_model(params["treated"], seed).fit(x[train & (d == 1)], y[train & (d == 1)]).predict(x[test])
    phi = pseudo_outcome(y, d, e, mu0, mu1)

    if "effect" not in params:
        params["effect"], tuning["effect"] = tune(x, phi, fold, grid, seed)
    return CateModel(
        control_model=make_model(params["control"], seed).fit(x[d == 0], y[d == 0]),
        treated_model=make_model(params["treated"], seed).fit(x[d == 1], y[d == 1]),
        effect_model=make_model(params["effect"], seed).fit(x, phi),
        params=params, tuning=tuning, effect_mean=float(phi.mean()),
    )


def cv_gain_over_constant(model: CateModel) -> float:
    """1 - (best cross-validated error of the effect model) / (error of predicting the training mean).

    Positive: the effect model predicts held-out pseudo-outcomes better than a constant. Needs the effect model
    to have been tuned on this sample.
    """
    rows = model.tuning["effect"]
    return 1 - min(r["cv_mse"] for r in rows) / rows[0]["cv_mse_constant"]


def with_constant_fallback(model: CateModel) -> CateModel:
    """The same model, predicting its training average effect for everyone if its CV gain is not positive."""
    return replace(model, constant=cv_gain_over_constant(model) <= 0)


def fit_causal_forest(x, y, d, cohort, fold, outcome_params: dict, seed: int):
    """Causal forest (econml CausalForestDML), a sensitivity check.

    Unlike the other models it estimates the chance of treatment, with a logistic regression that
    includes cohort indicators. Forest settings are tuned on the training sample by econml.
    """
    from econml.dml import CausalForestDML
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    cohorts = np.unique(cohort)
    w = (np.asarray(cohort)[:, None] == cohorts[None, 1:]).astype(float)
    splits = [(np.flatnonzero(fold != f), np.flatnonzero(fold == f)) for f in np.unique(fold)]
    forest = CausalForestDML(
        model_y=make_model(outcome_params, seed),
        model_t=make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        discrete_treatment=True, cv=len(splits), n_estimators=1000, random_state=seed, n_jobs=-1,
    )
    forest.tune(y, d, X=x, W=w)  # econml tunes on its own internal split, so it cannot use our folds
    forest.cv = splits
    forest.fit(y, d, X=x, W=w)
    return forest
