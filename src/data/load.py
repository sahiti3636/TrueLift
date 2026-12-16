"""Turn the raw megastudy file into two tidy tables.

panel.parquet         one row per participant-week: participant_id, week, visits, any_visit
participants.parquet  one row per participant: arm, cohort, covariates, assignment probability

Run: python -m src.data.load
"""

import numpy as np
import pandas as pd

from src.config import ROOT, load_config

PERSON_COLUMNS = [
    "treatment", "exp_condition", "intended_treatment", "intended_exp_condition",
    "cohort", "Lc", "signup_date_local", "age", "gender", "customer_state", "new_member",
]


def load_assignment_probabilities() -> pd.DataFrame:
    """Intended assignment percentages (supplement Tables S21a-b), long format."""
    wide = pd.read_csv(ROOT / "configs" / "assignment_probabilities.csv", index_col="arm")
    wide = wide.drop(columns="paper_number")
    wide.columns = wide.columns.str.removeprefix("cohort_").astype(int)
    return wide.rename_axis(columns="cohort_number").stack().rename("percent").reset_index()


def renormalise(probabilities: pd.DataFrame, available: pd.DataFrame) -> pd.DataFrame:
    """Rescale published percentages to sum to 1 over the arms present in each cohort.

    Needed because the published columns are rounded (they sum to 99.7-100.2) and
    because the authors removed the two Exercise Advice arms from nine cohorts.
    """
    kept = probabilities.merge(available, on=["arm", "cohort_number"])
    total = kept.groupby("cohort_number")["percent"].transform("sum")
    return kept.assign(p_published=kept["percent"] / total).drop(columns="percent")


def build_participants(raw: pd.DataFrame, cohort_numbers: dict) -> pd.DataFrame:
    distinct = raw.groupby("participant_id")[PERSON_COLUMNS].nunique(dropna=False)
    if (distinct > 1).any(axis=None):
        raise ValueError("a participant-level column varies within participant")

    people = raw.drop_duplicates("participant_id")[["participant_id", *PERSON_COLUMNS]]
    people = people.rename(columns={
        "treatment": "arm_code", "exp_condition": "arm",
        "intended_treatment": "intended_arm_code", "intended_exp_condition": "intended_arm",
        "Lc": "cohort_length", "signup_date_local": "signup_date", "customer_state": "state",
    })
    people["cohort_number"] = people["cohort"].map(cohort_numbers)
    if people["cohort_number"].isna().any():
        raise ValueError("cohort missing from configs/config.yaml")
    # Lc is stored with two different roundings inside most cohorts; keep one value.
    people["cohort_length"] = people.groupby("cohort")["cohort_length"].transform("max")
    people["signup_date"] = pd.to_datetime(people["signup_date"])

    first_week = raw.groupby("participant_id")["week"].min()
    people["n_pre_weeks"] = people["participant_id"].map(-first_week.clip(upper=0))

    available = people[["arm", "cohort_number"]].drop_duplicates()
    probabilities = renormalise(load_assignment_probabilities(), available)
    people = people.merge(probabilities, on=["arm", "cohort_number"], how="left", validate="m:1")
    if people["p_published"].isna().any():
        raise ValueError("arm without a published assignment probability")

    people["n_arm_cohort"] = people.groupby(["arm", "cohort"])["participant_id"].transform("size")
    people["p_realised"] = people["n_arm_cohort"] / people.groupby("cohort")["arm"].transform("size")
    return people.reset_index(drop=True)


def main() -> None:
    cfg = load_config()
    path = cfg["paths"]["raw"] / "StepUp Data" / "pptdata.csv"
    raw = pd.read_csv(path, index_col=0, dtype={"cohort": str})
    if raw.duplicated(["participant_id", "week"]).any():
        raise ValueError("duplicate participant-weeks")
    if not np.array_equal(raw["any_visit"], (raw["visits"] > 0).astype(int)):
        raise ValueError("any_visit disagrees with visits")

    people = build_participants(raw, cfg["cohorts"])
    panel = raw[["participant_id", "week", "visits", "any_visit"]]
    panel = panel.sort_values(["participant_id", "week"], ignore_index=True)

    cfg["paths"]["panel"].parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(cfg["paths"]["panel"], index=False)
    people.to_parquet(cfg["paths"]["participants"], index=False)
    print(f"{len(people):,} participants, {people['arm'].nunique()} arms, {len(panel):,} participant-weeks")


if __name__ == "__main__":
    main()
