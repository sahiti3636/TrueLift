import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.data.checks import allocation_test, balance_f_test, effective_sample
from src.data.load import build_participants, load_assignment_probabilities, renormalise


def raw_rows(**overrides):
    row = {
        "participant_id": "a", "week": 1, "treatment": "1234B", "exp_condition": "Placebo Control",
        "intended_treatment": "1234B", "intended_exp_condition": "Placebo Control", "cohort": "1234",
        "Lc": 10.0, "signup_date_local": "2018-04-20", "age": 30, "gender": "F",
        "customer_state": "CA", "new_member": 1,
    }
    rows = pd.DataFrame([row, row | {"week": -1}, row | {"week": -2}, row | {"participant_id": "b"}])
    return rows.assign(**overrides)


def test_published_probabilities_are_complete():
    table = load_assignment_probabilities()
    assert len(table) == 54 * 27
    assert table["arm"].nunique() == 54
    assert table.groupby("cohort_number")["percent"].sum().between(99.5, 100.5).all()


def test_cohort_numbers_are_a_permutation():
    assert sorted(load_config()["cohorts"].values()) == list(range(1, 28))


def test_renormalise_drops_absent_arms_and_sums_to_one():
    table = pd.DataFrame({"arm": ["a", "b", "c"], "cohort_number": 1, "percent": [10.0, 30.0, 60.0]})
    out = renormalise(table, pd.DataFrame({"arm": ["a", "b"], "cohort_number": 1}))
    assert out["p_published"].tolist() == [0.25, 0.75]


def test_build_participants_counts_pre_weeks():
    people = build_participants(raw_rows(), {"1234": 2}).set_index("participant_id")
    assert people["n_pre_weeks"].to_dict() == {"a": 2, "b": 0}
    assert people["p_realised"].eq(1).all()


def test_build_participants_rejects_varying_covariates():
    with pytest.raises(ValueError, match="varies within participant"):
        build_participants(raw_rows(age=[30, 31, 30, 30]), {"1234": 2})


def test_allocation_test_separates_correct_from_wrong_shares():
    rng = np.random.default_rng(0)
    arm = rng.choice(["a", "b", "c"], size=20_000, p=[0.5, 0.3, 0.2])
    people = pd.DataFrame({"arm": arm, "cohort_number": 1})
    right = pd.DataFrame({1: [50, 30, 20]}, index=["a", "b", "c"])
    wrong = pd.DataFrame({1: [40, 40, 20]}, index=["a", "b", "c"])
    assert allocation_test(people, "arm", right)["p"].item() > 0.001
    assert allocation_test(people, "arm", wrong)["p"].item() < 1e-10


def test_balance_f_test_ignores_cohort_differences_but_finds_arm_differences():
    rng = np.random.default_rng(1)
    cohort = pd.Series(rng.integers(0, 2, 10_000))
    # Arm odds depend on cohort, as in the study, so a pooled comparison would be confounded.
    arm = pd.Series(np.where(rng.random(10_000) < np.where(cohort == 1, 0.8, 0.2), "t", "c"))
    y = pd.Series(3.0 * cohort + rng.normal(size=10_000))
    assert balance_f_test(y, arm, cohort)[1] > 0.001
    assert balance_f_test(y + 0.3 * (arm == "t"), arm, cohort)[1] < 1e-10


def test_effective_sample_matches_hand_calculation():
    people = pd.DataFrame({"arm": "a", "cohort_length": [1.0] * 5, "n_arm_cohort": [4, 4, 4, 4, 1]})
    out = effective_sample(people).iloc[0]
    assert out["n"] == 5
    assert out["n_effective"] == pytest.approx(2**2 / (4 * 0.25**2 + 1))
