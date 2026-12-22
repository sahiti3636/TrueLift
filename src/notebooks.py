"""Build and run the thin notebooks in notebooks/, one per phase.

Each notebook reads the saved results of its phase and shows the key tables and figures. Set RERUN = True in
a notebook to recompute that phase first, through the same src/ function that `make` uses. Notebooks need
only results/, not the raw data, unless RERUN is True.

Run: python -m src.notebooks
"""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]

SETUP = """import json
import sys
from pathlib import Path

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
import pandas as pd
from IPython.display import Image, display

pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 60)
pd.set_option("display.precision", 3)
RESULTS = ROOT / "results"


def summary(name):
    return json.loads((RESULTS / name).read_text())


def figure(name):
    display(Image(filename=str(RESULTS / "figures" / name)))"""


def rerun(module: str, note: str = "") -> str:
    extra = f"  # {note}" if note else ""
    return f"""RERUN = False  # True recomputes this phase from the raw data{extra}
if RERUN:
    from {module} import main
    main()"""


NOTEBOOKS = {
    "00_data_audit": [
        ("md", "# Phase 0: data audit\n\nWhat the data holds and how people were assigned. Details: "
               "[`docs/data_dictionary.md`](../docs/data_dictionary.md)."),
        ("code", SETUP),
        ("code", rerun("src.data.checks", "needs data/raw and data/processed")),
        ("md", "## The sample"),
        ("code", """audit = summary("audit_summary.json")
{key: audit[key] for key in ["participants", "arms", "cohorts", "participant_weeks",
                             "received_arm_differs_from_intended", "no_pre_period",
                             "median_n_treated_arm", "median_effective_n_treated_arm"]}"""),
        ("md", "## Did assignment follow the published odds?\n\nThe published odds are rejected. With the odds of the "
               "\"Choice of Gain- or Loss-Framed\" arm doubled, the intended assignments are no longer rejected "
               "(p = 0.07). Later phases therefore use realised shares within each cohort."),
        ("code", """pd.DataFrame(audit["allocation_tests"]).T"""),
        ("md", "## Covariate balance across arms (standardised differences)"),
        ("code", """balance = pd.read_csv(RESULTS / "balance_standardised_differences.csv")
balance.assign(abs_smd=balance["smd"].abs()).groupby("covariate")["abs_smd"].describe()[["mean", "max"]]"""),
    ],
    "01_replication": [
        ("md", "# Phase 1: replicate the paper\n\nOur rerun of the authors' regression against the published "
               "estimates. Details: [`docs/replication_notes.md`](../docs/replication_notes.md)."),
        ("code", SETUP),
        ("code", rerun("src.effects.replicate", "needs data/processed; about a minute")),
        ("code", """rep = summary("replication_summary.json")
pd.DataFrame(rep["tables"]).T[["correlation", "largest_gap_estimate", "significant_and_positive",
                               "significance_disagreements"]]"""),
        ("code", """{key: rep[key] for key in ["share_significant", "significant_effect_range_relative", "top_arm"]}"""),
        ("code", """figure("replication.png")"""),
    ],
    "02_effects_cuped": [
        ("md", "# Phase 2: which programmes increased gym visits?\n\nThree estimators within cohort, and "
               "multiple-testing control. Details: [`docs/effects_notes.md`](../docs/effects_notes.md)."),
        ("code", SETUP),
        ("code", rerun("src.effects.estimate", "needs data/processed")),
        ("code", """eff = summary("effects_summary.json")
pd.DataFrame(eff["methods"]).T[["median_se", "significant_raw", "significant_bh", "significant_holm", "top_arm"]]"""),
        ("code", """eff["median_variance_reduction"]"""),
        ("md", "## Top ten arms, main estimator (regression adjustment)"),
        ("code", """effects = pd.read_csv(RESULTS / "effects.csv")
main = effects[effects["method"] == "regression"].sort_values("estimate", ascending=False)
main[["arm", "estimate", "ci_low", "ci_high", "p_bh", "p_holm"]].head(10)"""),
        ("code", """figure("effects_forest.png")
figure("variance_reduction.png")"""),
    ],
    "03_winners_curse": [
        ("md", "# Phase 3: is the winning programme as good as it looks?\n\nEmpirical-Bayes shrinkage and "
               "repeated half-splits. Details: [`docs/winners_notes.md`](../docs/winners_notes.md)."),
        ("code", SETUP),
        ("code", rerun("src.winners.analyse", "needs data/processed; about 40 seconds")),
        ("code", """win = summary("winners_summary.json")
{key: win["main"][key] for key in ["winner", "winner_raw", "winner_shrunk", "winner_shrunk_95",
                                   "winner_raw_lift", "winner_shrunk_lift", "chance_winner_is_truly_best"]}"""),
        ("code", """{key: win["split_sample"][key] for key in ["mean_first_half_estimate", "mean_second_half_estimate",
                                           "overstatement_raw", "overstatement_shrunk",
                                           "reduction_in_absolute_bias", "same_winner_in_both_halves"]}"""),
        ("code", """shr = pd.read_csv(RESULTS / "winners_shrinkage.csv")
shr[shr["analysis"] == "main"].nlargest(5, "raw")[["arm", "raw", "shrunk", "shrunk_low", "shrunk_high",
                                                   "chance_truly_best"]]"""),
        ("code", """figure("winners_splits.png")
figure("winners_shrinkage.png")"""),
    ],
    "04_hte": [
        ("md", "# Phase 4: do programme effects differ between people?\n\nDR-learner, calibration test, GATES and "
               "ranking curves on the evaluation half. Details: [`docs/hte_notes.md`](../docs/hte_notes.md)."),
        ("code", SETUP),
        ("code", rerun("src.hte.analyse", "needs data/processed; about 7 minutes")),
        ("code", """tests = pd.read_csv(RESULTS / "hte_tests.csv")
tests[tests["model"] == "DR-learner"][["comparison", "n_evaluation", "ate", "slope", "slope_se", "slope_p",
                                       "slope_p_holm", "detected"]]"""),
        ("code", """tests.pivot(index="comparison", columns="model", values="slope_p")"""),
        ("code", """summary("hte_summary.json")["repeated_splits"]"""),
        ("code", """figure("hte_gates.png")
figure("hte_toc.png")"""),
    ],
    "05_policy": [
        ("md", "# Phase 5: personalised policy within a budget\n\nPolicies built on the training half, valued on "
               "the evaluation half with doubly robust estimates. Details: "
               "[`docs/policy_notes.md`](../docs/policy_notes.md)."),
        ("code", SETUP),
        ("code", rerun("src.policy.analyse", "needs data/processed; about 20 seconds")),
        ("code", """summary("policy_summary.json")["main_comparison_personalised_minus_best_single"]"""),
        ("code", """values = pd.read_csv(RESULTS / "policy_values.csv")
values[values["cost_scenario"] == "high"][["policy", "gain_vs_control", "gain_vs_control_low",
                                           "gain_vs_control_high", "spend", "extra_visits_per_dollar"]]"""),
        ("code", """figure("policy_values.png")"""),
    ],
    "06_short_vs_long": [
        ("md", "# Phase 6: do effects last after incentives stop?\n\nEffects in weeks 5-8 and 5-14 against weeks "
               "1-4. Details: [`docs/longterm_notes.md`](../docs/longterm_notes.md)."),
        ("code", SETUP),
        ("code", rerun("src.longterm.analyse", "needs data/processed; about 40 seconds")),
        ("code", """lt = summary("longterm_summary.json")
pd.DataFrame(lt["significance_counts"]).T"""),
        ("code", """{key: lt["weeks_5_8"][key] for key in ["mean_effect_during", "mean_effect_after", "mean_effect_after_95",
                                       "spearman_raw", "true_effect_correlation_rho", "rho_95"]} | lt["weeks_5_8"]["exploratory"]"""),
        ("code", """pd.read_csv(RESULTS / "longterm_policies.csv")[["policy", "gain_after", "gain_after_low", "gain_after_high"]]"""),
        ("code", """figure("longterm_scatter.png")"""),
    ],
}


def build(name: str, cells: list[tuple[str, str]]) -> nbformat.NotebookNode:
    notebook = nbformat.v4.new_notebook()
    notebook.cells = [nbformat.v4.new_markdown_cell(text) if kind == "md" else nbformat.v4.new_code_cell(text)
                      for kind, text in cells]
    notebook.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    return notebook


def main() -> None:
    folder = ROOT / "notebooks"
    folder.mkdir(exist_ok=True)
    for name, cells in NOTEBOOKS.items():
        notebook = build(name, cells)
        NotebookClient(notebook, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(folder)}}).execute()
        for cell in notebook.cells:  # keep diffs small: no execution timestamps
            cell.get("metadata", {}).pop("execution", None)
        nbformat.write(notebook, folder / f"{name}.ipynb")
        print(f"wrote notebooks/{name}.ipynb")


if __name__ == "__main__":
    main()
