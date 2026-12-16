"""Phase 0 data audit: allocation, balance and how much information each arm carries.

Estimates no treatment effects. Run: python -m src.data.checks
"""

import json

import numpy as np
import pandas as pd
from scipy import stats

from src.config import load_config
from src.data.load import load_assignment_probabilities

CHOICE = "Choice of Gain- or Loss-Framed Micro-Incentives"
GAIN = "Gain-Framed Micro-Incentives"
LOSS = "Loss-Framed Micro-Incentives"


def allocation_test(people: pd.DataFrame, arm_column: str, percent: pd.DataFrame) -> pd.DataFrame:
    """Chi-square test per cohort of observed arm counts against expected shares.

    `percent` is arm x cohort_number. Only arms present in a cohort's analysis sample
    are tested, with expected shares rescaled over them.
    """
    rows = []
    for cohort, group in people.groupby("cohort_number"):
        arms = group["arm"].unique()
        observed = group[arm_column].value_counts().reindex(arms, fill_value=0)
        expected = percent.loc[arms, cohort]
        expected = expected / expected.sum() * observed.sum()
        chi2 = float(((observed - expected) ** 2 / expected).sum())
        df = len(arms) - 1
        rows.append({"cohort_number": cohort, "chi2": chi2, "df": df, "p": stats.chi2.sf(chi2, df)})
    return pd.DataFrame(rows)


def double_choice_arm(percent: pd.DataFrame) -> pd.DataFrame:
    """Hypothesis suggested by the data: the Choice arm was assigned twice its published share.

    In cohort 20, where this study's three arms were published as 20/20/20, the same 60%
    becomes 30/15/15.
    """
    fixed = percent.copy()
    fixed.loc[CHOICE] *= 2
    fixed.loc[[CHOICE, GAIN, LOSS], 20] = [30.0, 15.0, 15.0]
    return fixed


def balance_f_test(y: pd.Series, arm: pd.Series, cohort: pd.Series) -> tuple[float, float]:
    """F-test that arms share the same mean of y, after cohort fixed effects (unweighted OLS)."""
    keep = y.notna()
    outcome = y[keep].to_numpy(float)
    cohorts = pd.get_dummies(cohort[keep]).to_numpy(float)
    arms = pd.get_dummies(arm[keep], drop_first=True).to_numpy(float)

    def residual_ss(design: np.ndarray) -> float:
        beta = np.linalg.lstsq(design, outcome, rcond=None)[0]
        return float(((outcome - design @ beta) ** 2).sum())

    full = np.hstack([cohorts, arms])
    df1, df2 = arms.shape[1], len(outcome) - full.shape[1]
    rss = residual_ss(full)
    f = (residual_ss(cohorts) - rss) / df1 / (rss / df2)
    return f, float(stats.f.sf(f, df1, df2))


def effective_sample(people: pd.DataFrame) -> pd.DataFrame:
    """Kish effective sample size per arm under the authors' cohort weights.

    Each person in arm g, cohort c gets total weight L_c / N_gc. This ignores the
    regression's other features, so read it as a rough guide to precision.
    """
    weight = people["cohort_length"] / people["n_arm_cohort"]
    grouped = people.assign(w=weight, w2=weight**2).groupby("arm")
    out = grouped.agg(n=("w", "size"), smallest_cell=("n_arm_cohort", "min"))
    out["n_effective"] = grouped["w"].sum() ** 2 / grouped["w2"].sum()
    out["share_kept"] = out["n_effective"] / out["n"]
    return out.sort_values("n_effective").reset_index()


def baseline_covariates(people: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    weeks = panel[panel["week"].between(-4, -1)].pivot(index="participant_id", columns="week", values="visits")
    weeks = weeks.reindex(people["participant_id"])
    return pd.DataFrame({
        "age": people["age"].to_numpy(),
        "female": people["gender"].eq("F").astype(int).to_numpy(),
        "new_member": people["new_member"].to_numpy(),
        "n_pre_weeks": people["n_pre_weeks"].to_numpy(),
        "visits_week_minus_1": weeks[-1].to_numpy(),
        "visits_week_minus_2": weeks[-2].to_numpy(),
        # Missing pre-period weeks count as 0, as in the authors' balance_models.R:16
        "mean_visits_last_4_pre_weeks": weeks.fillna(0).mean(axis=1).to_numpy(),
    }, index=people.index)


def week_boundary(panel: pd.DataFrame) -> dict:
    """Is the sign-up day counted in both week -1 and week 1?

    Both weeks can hold 8 visits. If they shared a day, anyone with 8 visits in one would have
    at least 1 in the other, so a single counter-example rules sharing out.
    """
    weeks = panel[panel["week"].isin([-1, 1])].pivot(index="participant_id", columns="week", values="visits")
    return {
        "eight_in_week_minus_1": int((weeks[-1] == 8).sum()),
        "of_which_none_in_week_1": int(((weeks[-1] == 8) & (weeks[1] == 0)).sum()),
        "eight_in_week_1": int((weeks[1] == 8).sum()),
        "of_which_none_in_week_minus_1": int(((weeks[1] == 8) & (weeks[-1] == 0)).sum()),
    }


def weighted_balance(people: pd.DataFrame, panel: pd.DataFrame, control: str) -> tuple:
    """Covariate balance under the authors' weights, as in their balance_models.R.

    Returns joint F-tests (HC1 standard errors), each arm's standardised difference from
    control, and the overall mean and SD of visits in weeks -4 to -1.
    """
    covariates = baseline_covariates(people, panel)
    names = ["age", "n_pre_weeks", "mean_visits_last_4_pre_weeks", "female"]
    weight = (people["cohort_length"] / people["n_arm_cohort"]).to_numpy()
    arms = pd.get_dummies(people["arm"]).drop(columns=control)
    cohorts = pd.get_dummies(people["cohort"])
    design = np.hstack([arms.to_numpy(float), cohorts.to_numpy(float)])
    k, (n, n_columns) = arms.shape[1], design.shape
    bread = np.linalg.inv(design.T @ (weight[:, None] * design))

    f_rows, differences = [], []
    for name in names:
        y = covariates[name].to_numpy(float)
        beta = bread @ design.T @ (weight * y)
        score = design * (weight * (y - design @ beta))[:, None]
        covariance = n / (n - n_columns) * bread @ score.T @ score @ bread
        f = beta[:k] @ np.linalg.solve(covariance[:k, :k], beta[:k]) / k
        f_rows.append({"covariate": name, "F": f, "p": stats.f.sf(f, k, n - n_columns)})
        differences.append(pd.DataFrame({"covariate": name, "arm": arms.columns, "difference": beta[:k],
                                         "smd": beta[:k] / y.std(ddof=1)}))
    visits = covariates["mean_visits_last_4_pre_weeks"]
    return pd.DataFrame(f_rows), pd.concat(differences), {"mean": float(visits.mean()), "sd": float(visits.std())}


def main() -> None:
    cfg = load_config()
    people = pd.read_parquet(cfg["paths"]["participants"])
    panel = pd.read_parquet(cfg["paths"]["panel"])
    results = cfg["paths"]["results"]
    results.mkdir(exist_ok=True)

    percent = load_assignment_probabilities().pivot(index="arm", columns="cohort_number", values="percent")
    tables, overall = [], {}
    for shares_name, shares in [("published", percent), ("choice_doubled", double_choice_arm(percent))]:
        for column in ["intended_arm", "arm"]:
            table = allocation_test(people, column, shares)
            chi2, df = float(table["chi2"].sum()), int(table["df"].sum())
            label = "intended" if column == "intended_arm" else "received"
            overall[f"{label}_vs_{shares_name}"] = {"chi2": chi2, "df": df, "p": float(stats.chi2.sf(chi2, df))}
            tables.append(table.assign(assignment=label, expected_shares=shares_name))
    pd.concat(tables).to_csv(results / "audit_allocation_by_cohort.csv", index=False)

    covariates = baseline_covariates(people, panel)
    balance = pd.DataFrame(
        [(name, *balance_f_test(covariates[name], people["arm"], people["cohort_number"])) for name in covariates],
        columns=["covariate", "F", "p"],
    )
    balance.to_csv(results / "audit_balance.csv", index=False)

    sizes = effective_sample(people)
    sizes.to_csv(results / "audit_effective_sample.csv", index=False)

    cohorts = people.groupby(["cohort_number", "cohort"]).agg(
        n=("arm", "size"), arms=("arm", "nunique"), first_signup=("signup_date", "min"),
        last_signup=("signup_date", "max"), length=("cohort_length", "first"),
        share_not_intended_arm=("arm", lambda s: (s != people.loc[s.index, "intended_arm"]).mean()),
    ).reset_index()
    cohorts["share_of_people"] = cohorts["n"] / cohorts["n"].sum()
    cohorts["share_of_weight"] = cohorts["length"] / cohorts["length"].sum()
    cohorts.to_csv(results / "audit_cohorts.csv", index=False)

    published = pd.read_csv(cfg["paths"]["raw"] / "Regression Output" / "main_coef.csv", index_col=0)
    median_se = float(published.loc[published["factor"] != cfg["control_arm"], "sd"].median())
    treated = sizes[sizes["arm"] != cfg["control_arm"]]
    summary = {
        "participants": len(people),
        "arms": int(people["arm"].nunique()),
        "participant_weeks": len(panel),
        "cohorts": int(people["cohort"].nunique()),
        "received_code_differs_from_intended": int((people["arm_code"] != people["intended_arm_code"]).sum()),
        "received_arm_differs_from_intended": int((people["arm"] != people["intended_arm"]).sum()),
        "no_pre_period": int((people["n_pre_weeks"] == 0).sum()),
        "allocation_tests": overall,
        "week_boundary": week_boundary(panel),
        "median_n_treated_arm": float(treated["n"].median()),
        "median_effective_n_treated_arm": float(treated["n_effective"].median()),
        "median_published_se": median_se,
        "effect_detectable_with_80pct_power": (stats.norm.ppf(0.975) + stats.norm.ppf(0.8)) * median_se,
    }
    (results / "audit_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print(balance.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
