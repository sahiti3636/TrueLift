import numpy as np
import pandas as pd
import pytest
from scipy import stats

from src.data.covariates import pre_period_covariates
from src.effects.ate import cohort_shares, estimate_effects
from src.effects.multitest import benjamini_hochberg, holm

EFFECTS = {"a": 0.4, "b": 0.0, "control": 0.0}


def simulate(rng, n=6000):
    """Arm odds, baseline visits and the covariate slope all differ, so naive pooling is biased."""
    cohort = rng.integers(0, 3, n)
    odds = np.array([[0.7, 0.2, 0.1], [0.1, 0.6, 0.3], [0.3, 0.3, 0.4]])
    arm = np.array(["a", "b", "control"])[(rng.random(n)[:, None] > odds[cohort].cumsum(axis=1)).sum(axis=1)]
    x = rng.normal(size=(n, 2)) + 0.5 * cohort[:, None]
    slope = np.where(arm == "a", 1.3, 1.0)
    # Centring x within cohort keeps the average effect equal to EFFECTS despite the arm-specific slope.
    centred = x[:, 0] - 0.5 * cohort
    y = 2.0 * cohort + slope * centred + 0.5 * x[:, 1] + pd.Series(arm).map(EFFECTS).to_numpy() + rng.normal(size=n)
    return y, arm, cohort, x


@pytest.mark.parametrize("options", [{}, {"shared_slope": True}, {"weights": "precision"}])
@pytest.mark.parametrize("adjust", [False, True])
def test_estimates_are_unbiased_and_errors_calibrated(options, adjust):
    rng = np.random.default_rng(0)
    draws, variances, covariances = [], [], []
    for _ in range(400):
        y, arm, cohort, x = simulate(rng, n=1200)
        result = estimate_effects(y, arm, cohort, "control", x=x if adjust else None, **options)
        draws.append(result.estimate)
        variances.append(result.se**2)
        covariances.append(result.covariance.loc["a", "b"])
    draws = pd.DataFrame(draws)
    truth = pd.Series({"a": 0.4, "b": 0.0})
    assert ((draws.mean() - truth).abs() < 4 * draws.std() / 20).all()
    assert pd.DataFrame(variances).mean().to_numpy() == pytest.approx(draws.var().to_numpy(), rel=0.25)
    assert np.mean(covariances) == pytest.approx(draws.cov().loc["a", "b"], rel=0.35)


def test_adjustment_reduces_error():
    y, arm, cohort, x = simulate(np.random.default_rng(1))
    raw = estimate_effects(y, arm, cohort, "control").se
    cuped = estimate_effects(y, arm, cohort, "control", x=x[:, :1], shared_slope=True).se
    full = estimate_effects(y, arm, cohort, "control", x=x).se
    assert (full < cuped).all() and (cuped < raw).all()


def test_matches_interacted_regression_in_one_cohort():
    rng = np.random.default_rng(2)
    n = 500
    arm, x = rng.choice(["t", "control"], n), rng.normal(size=n)
    y = 1 + 0.5 * (arm == "t") + x * (1 + (arm == "t")) + rng.normal(size=n)
    t, centred = (arm == "t").astype(float), x - x.mean()
    beta = np.linalg.lstsq(np.column_stack([np.ones(n), t, centred, t * centred]), y, rcond=None)[0]
    result = estimate_effects(y, arm, np.zeros(n), "control", x=x)
    assert result.estimate["t"] == pytest.approx(beta[1])


def test_shares_skip_cohorts_missing_the_arm():
    counts = np.array([[10, 0, 5], [20, 30, 5]])
    people = cohort_shares(counts, control=1, weights="people", length=np.ones(3))
    assert people[0].tolist() == pytest.approx([0.75, 0, 0.25])
    by_length = cohort_shares(counts, control=1, weights="length", length=np.array([1.0, 5.0, 3.0]))
    assert by_length[0].tolist() == pytest.approx([0.25, 0, 0.75])


def test_corrections_match_worked_example():
    p = pd.Series([0.01, 0.04, 0.03, 0.005], index=list("abcd"))
    assert holm(p).tolist() == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert benjamini_hochberg(p).tolist() == pytest.approx([0.02, 0.04, 0.04, 0.02])
    rng = np.random.default_rng(3)
    many = pd.Series(rng.uniform(size=50) ** 2)
    assert benjamini_hochberg(many).to_numpy() == pytest.approx(stats.false_discovery_control(many))


def test_covariates_never_use_weeks_after_the_window():
    people = pd.DataFrame({"participant_id": ["a", "b"], "new_member": 1, "age": 30, "gender": "F"})
    panel = pd.DataFrame([("a", -3, 2), ("a", -2, 4), ("a", -1, 6), ("a", 1, 7), ("b", -1, 5), ("b", 1, 7)],
                         columns=["participant_id", "week", "visits"])
    full = pre_period_covariates(people, panel, (-4, -1))
    assert full["recent_visits"].tolist() == [3.0, 1.25]
    assert full["history_visits"].tolist() == [4.0, 5.0]
    without = pre_period_covariates(people, panel, (-5, -2))
    assert without["recent_visits"].tolist() == [1.5, 0.0]
    assert without["no_history"].tolist() == [0.0, 1.0]
    assert without["n_pre_weeks"].tolist() == [2.0, 0.0]
