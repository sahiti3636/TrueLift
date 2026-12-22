"""Phase 5 figure: what each policy adds, and at what cost."""

from pathlib import Path

import numpy as np
import pandas as pd

from src.viz.style import BLUE, GRAY, INK, LIGHT_BLUE, MUTED, clean, finish, new_figure


def _title(table: pd.DataFrame) -> str:
    row = table.loc["Personalised"]
    if row["gain_vs_best_single_low"] > 0:
        return "Personalising beats giving everyone the best single arm"
    return "Personalising does not beat giving everyone the best single arm"


def plot_policies(table: pd.DataFrame, budgets: list[float], best_arm: str, path: Path) -> None:
    figure, (left, right) = new_figure(14, 5.6, columns=2)
    main_budget = 1.08 if 1.08 in budgets else budgets[0]
    rows = [("Random arm", "Random arm (no budget)"),
            ("Best single arm", f"Best single arm: {best_arm}"),
            ("Personalised", "Personalised (no budget)"),
            (f"Personalised within ${main_budget:.2f}", f"Personalised within ${main_budget:.2f}"),
            (f"One arm within ${main_budget:.2f}", f"One arm, share treated, ${main_budget:.2f} (exploratory)")]
    for i, (name, label) in enumerate(reversed(rows)):
        row = table.loc[name]
        left.hlines(i, row["gain_vs_control_low"], row["gain_vs_control_high"], color=LIGHT_BLUE, linewidth=3)
        left.plot(row["gain_vs_control"], i, "o", color=BLUE, markersize=8, markeredgecolor="white")
        left.text(row["gain_vs_control_high"] + 0.01, i, f"{row['gain_vs_control']:+.2f}", va="center",
                  color=INK, fontsize=9.5)
    clean(left)
    left.grid(axis="y", visible=False)
    left.axvline(0, color=INK, linewidth=0.8)
    left.set_yticks(range(len(rows)), [label for _, label in reversed(rows)], color=INK, fontsize=9.5)
    left.set_xlabel("Extra weekly visits per person vs control (95% CI)", color=MUTED)
    left.set_title("Gain from each policy", loc="left", color=INK, fontsize=11)
    left.set_xlim(left=min(0, table["gain_vs_control_low"].min()) - 0.02,
                  right=table["gain_vs_control_high"].max() + 0.08)

    for prefix, color, label in (("Personalised within", BLUE, "Personalised within budget"),
                                 ("One arm within", GRAY, "One arm, share treated (exploratory)")):
        sub = table.loc[[f"{prefix} ${b:.2f}" for b in budgets]]
        right.errorbar(sub["spend"], sub["gain_vs_control"],
                       yerr=[sub["gain_vs_control"] - sub["gain_vs_control_low"],
                             sub["gain_vs_control_high"] - sub["gain_vs_control"]],
                       fmt="-o", color=color, ecolor=color, elinewidth=1, capsize=0, markersize=6,
                       markeredgecolor="white", label=label, alpha=0.9)
        if prefix == "Personalised within":
            for b, (_, r) in zip(budgets, sub.iterrows()):
                right.annotate(f"${b:.2f}\nbudget", (r["spend"], r["gain_vs_control_high"]), textcoords="offset points",
                               xytext=(0, 4), ha="center", va="bottom", color=MUTED, fontsize=8.5, zorder=5,
                               bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
    for name, marker, label in (("Best single arm", "s", f"Best single arm ({best_arm})"),
                                ("Personalised", "D", "Personalised (no budget)")):
        r = table.loc[name]
        right.errorbar(r["spend"], r["gain_vs_control"],
                       yerr=[[r["gain_vs_control"] - r["gain_vs_control_low"]], [r["gain_vs_control_high"] - r["gain_vs_control"]]],
                       fmt=marker, color=INK, ecolor=INK, elinewidth=1, markersize=6, label=label)
    clean(right)
    right.set_xscale("log")
    right.axhline(0, color=INK, linewidth=0.8)
    right.set_ylim(top=table["gain_vs_control_high"].max() + 0.06)
    ticks = [0.25, 0.5, 1, 2, 5, 10, 20]
    right.set_xticks(ticks, [f"${t:g}" for t in ticks])
    right.minorticks_off()
    right.set_xlabel("Estimated incentive spend per person over 4 weeks (log scale)", color=MUTED)
    right.set_ylabel("Extra weekly visits per person vs control", color=MUTED)
    right.set_title("Gain against spend", loc="left", color=INK, fontsize=11)
    right.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    finish(figure, path, _title(table),
           "Evaluation half, doubly robust estimates, 2,000 bootstrap draws within arm x cohort cells. Costs assume every "
           "reward earned is paid at the higher (planned-visit) rate.", footer=0.05)
