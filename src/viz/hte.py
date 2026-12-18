"""Phase 4 figures: one panel per comparison, DR-learner only."""

import textwrap
from pathlib import Path

import numpy as np
import pandas as pd

from src.viz.style import BLUE, INK, LIGHT_BLUE, MUTED, clean, finish, new_figure


def _panel_title(axis, name: str, row: pd.Series) -> None:
    label = "\n".join(textwrap.wrap(name, 22))
    axis.set_title(f"{label}\nslope {row['slope']:.2f}, p = {row['slope_p']:.2f}", fontsize=9.5, color=INK, loc="left")


def _title(tests: pd.DataFrame) -> str:
    found = int(tests["detected"].sum())
    if found == 0:
        return "No comparison shows detectable differences in who benefits"
    return f"Detectable differences in who benefits in {found} of {len(tests)} comparisons"


def plot_gates(gates: pd.DataFrame, tests: pd.DataFrame, names: list[str], path: Path) -> None:
    figure, axes = new_figure(14, 4.4, columns=len(names))
    low = (gates["estimate"] - 1.96 * gates["se"]).min()
    high = (gates["estimate"] + 1.96 * gates["se"]).max()
    for axis, name in zip(axes, names):
        table = gates[gates["comparison"] == name]
        clean(axis)
        axis.grid(axis="x", visible=False)
        axis.axhline(0, color=INK, linewidth=0.8)
        axis.axhline(tests.loc[name, "ate"], color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
        axis.errorbar(table["group"], table["estimate"], yerr=1.96 * table["se"], fmt="o", color=BLUE,
                      ecolor=LIGHT_BLUE, elinewidth=2, capsize=0, markersize=6, markeredgecolor="white")
        axis.set_xticks(table["group"])
        axis.set_ylim(low - 0.05, high + 0.05)
        axis.set_xlabel("Fifth of predicted effect\n(1 = lowest)", color=MUTED, fontsize=9)
        _panel_title(axis, name, tests.loc[name])
    axes[0].set_ylabel("Extra visits per week (95% CI)", color=MUTED)
    finish(figure, path, _title(tests.loc[names]),
           "Evaluation half. People grouped by DR-learner predicted effect; dashed line = average effect. "
           "Slope = calibration test (1 = predictions right, 0 = no information).", footer=0.06)


def plot_toc(toc: pd.DataFrame, tests: pd.DataFrame, names: list[str], path: Path) -> None:
    figure, axes = new_figure(14, 4.2, columns=len(names))
    for axis, name in zip(axes, names):
        curve = toc[toc["comparison"] == name]
        clean(axis)
        axis.axhline(0, color=INK, linewidth=0.8)
        axis.fill_between(curve["q"], curve["low"], curve["high"], color=LIGHT_BLUE, alpha=0.35, linewidth=0)
        axis.plot(curve["q"], curve["toc"], color=BLUE, linewidth=2)
        axis.set_xlim(0, 1)
        axis.set_xticks(np.linspace(0, 1, 5), ["0", "25%", "50%", "75%", "100%"])
        axis.set_xlabel("Share treated, highest predicted first", color=MUTED, fontsize=9)
        row = tests.loc[name]
        axis.set_title("\n".join(textwrap.wrap(name, 22)) + f"\nAUTOC {row['autoc']:+.3f}, p = {row['autoc_p']:.2f}",
                       fontsize=9.5, color=INK, loc="left")
    axes[0].set_ylabel("Effect in top group minus average", color=MUTED)
    finish(figure, path, "Treating people with the highest predicted effect first gains nothing detectable",
           "Evaluation half, DR-learner. Band = 95% bootstrap interval within arm x cohort cells. "
           "A curve above zero means the model finds people who benefit more.", footer=0.06)
