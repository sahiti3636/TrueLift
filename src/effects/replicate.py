"""Phase 1: reproduce the paper's main results and compare them with the published tables.

Run: python -m src.effects.replicate
"""

import json

import pandas as pd
from scipy import stats

from src.config import ROOT, load_config
from src.data.checks import weighted_balance
from src.effects.fixed_effects import FixedEffectsFit, fit
from src.viz.replication import plot_agreement

PERSON = ["participant_id", "arm", "intended_arm", "cohort", "cohort_length"]


def published_tables() -> pd.DataFrame:
    table = pd.read_csv(ROOT / "configs" / "published_estimates.csv", dtype={"p": str})
    return table.rename(columns={"estimate": "published_estimate", "se": "published_se", "p": "published_p",
                                 "n": "published_n"})


def compare(result: FixedEffectsFit, period: str, table: str, published: pd.DataFrame) -> pd.DataFrame:
    ours = pd.DataFrame({"estimate": result.estimate[period], "se": result.se[period]})
    ours["p"] = 2 * stats.norm.sf((ours["estimate"] / ours["se"]).abs())
    out = published[published["table"] == table].merge(ours, left_on="arm", right_index=True, validate="1:1")
    if len(out) != len(ours):
        raise ValueError(f"{table}: arms do not match the published table")
    return out


def agreement(table: pd.DataFrame) -> dict:
    significant = table["p"] < 0.05
    published_significant = table["published_p"].str.lstrip("<").astype(float) < 0.05
    return {
        "largest_gap_estimate": float((table["estimate"] - table["published_estimate"]).abs().max()),
        "largest_gap_se": float((table["se"] - table["published_se"]).abs().max()),
        "correlation": float(table["estimate"].corr(table["published_estimate"])),
        "significant_and_positive": int((significant & (table["estimate"] > 0)).sum()),
        "significance_disagreements": int((significant != published_significant).sum()),
    }


def including_excluded(raw_path) -> pd.DataFrame:
    """Participant-weeks with duplicate sign-ups and bug-affected people kept (robustness check #4)."""
    columns = ["participant_id", "week", "visits", "exp_condition", "cohort", "Lc"]
    rows = pd.read_csv(raw_path / "StepUp Data" / "ppt_w_dropped.csv", usecols=columns, dtype={"cohort": str})
    return rows.rename(columns={"exp_condition": "arm", "Lc": "cohort_length"})


def main() -> None:
    cfg = load_config()
    people = pd.read_parquet(cfg["paths"]["participants"])
    panel = pd.read_parquet(cfg["paths"]["panel"]).merge(people[PERSON], on="participant_id")
    published, control, results = published_tables(), cfg["control_arm"], cfg["paths"]["results"]

    during = {"during": tuple(cfg["weeks"]["intervention"])}
    with_post = during | {"post": tuple(cfg["weeks"]["post_short"])}
    to_week_4, to_week_8 = panel[panel["week"] <= 4], panel[panel["week"] <= 8]
    intended = to_week_4.drop(columns="arm").rename(columns={"intended_arm": "arm"})

    main_fit = fit(to_week_4, "visits", during, control)
    post_fit = fit(to_week_8, "visits", with_post, control)
    specs = [
        ("ED6_visits_weeks_1_4", "during", main_fit),
        ("ED7_any_visit_weeks_1_4", "during", fit(to_week_4, "any_visit", during, control)),
        ("ED9_visits_weeks_5_8", "post", post_fit),
        ("S7_intended_arm", "during", fit(intended, "visits", during, control)),
        ("S13_including_excluded", "during", fit(including_excluded(cfg["paths"]["raw"]), "visits", during, control)),
    ]
    tables, summary = [], {"tables": {}}
    for name, period, result in specs:
        table = compare(result, period, name, published)
        tables.append(table)
        summary["tables"][name] = agreement(table) | {
            "rows": result.n_rows, "participants": result.n_participants,
            "r_squared_adjusted": result.r_squared_adjusted,
        }
    pd.concat(tables).to_csv(results / "replication.csv", index=False)

    main_table = tables[0]
    weeks_1_4 = panel[(panel["arm"] == control) & panel["week"].between(1, 4)]
    control_mean = float(weeks_1_4["visits"].mean())
    winners = main_table[(main_table["p"] < 0.05) & (main_table["estimate"] > 0)]
    f_equal, f_null = main_fit.wald("during", equal_only=True), post_fit.wald("post", equal_only=False)
    summary |= {
        "control_mean_visits": control_mean,
        "share_significant": len(winners) / len(main_table),
        "significant_effect_range": [float(winners["estimate"].min()), float(winners["estimate"].max())],
        "significant_effect_range_relative": [float(winners["estimate"].min() / control_mean),
                                              float(winners["estimate"].max() / control_mean)],
        "smallest_p": float(main_table["p"].min()),
        "top_arm": main_table.loc[main_table["estimate"].idxmax(), "arm"],
        "f_test_effects_equal_weeks_1_4": {"F": f_equal[0], "df": f_equal[1], "p": f_equal[2]},
        "f_test_no_effects_weeks_5_8": {"F": f_null[0], "df": f_null[1], "p": f_null[2]},
    }

    f_tests, differences, pre_visits = weighted_balance(people, panel, control)
    f_tests.to_csv(results / "balance_f_tests.csv", index=False)
    differences.to_csv(results / "balance_standardised_differences.csv", index=False)
    summary["pre_period_visits"] = pre_visits
    summary["standardised_differences"] = {
        "largest_absolute": float(differences["smd"].abs().max()),
        "share_above_0.1": float((differences["smd"].abs() > 0.1).mean()),
        "n": len(differences),
    }
    (results / "replication_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    plot_agreement(tables[0], tables[2], results / "figures" / "replication.png")
    print(json.dumps(summary, indent=2))
    print(f_tests.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
