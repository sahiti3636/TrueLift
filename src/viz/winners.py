"""Phase 3 figures."""

from pathlib import Path

import numpy as np
import pandas as pd

from src.viz.style import BLUE, GRAY, INK, MUTED, clean, finish, new_figure


def plot_shrinkage(table: pd.DataFrame, mu: float, path: Path) -> None:
    table = table.sort_values("raw", ignore_index=True)
    figure, axis = new_figure(10, 13)
    axis.axvline(mu, color=MUTED, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
    axis.hlines(table.index, table["shrunk"], table["raw"], color=GRAY, linewidth=1.5, zorder=2)
    axis.scatter(table["raw"], table.index, s=44, facecolor="white", edgecolor=MUTED, linewidth=1.4, zorder=3,
                 label="Raw estimate")
    axis.scatter(table["shrunk"], table.index, s=52, color=BLUE, edgecolor="white", linewidth=1.2, zorder=4,
                 label="After shrinkage")
    clean(axis)
    axis.grid(axis="y", visible=False)
    axis.set_yticks(table.index, table["arm"], fontsize=8.5, color=INK)
    axis.set_ylim(-0.8, len(table) + 0.6)
    axis.text(mu, len(table) - 0.1, f"average programme +{mu:.2f}", ha="center", va="bottom", color=MUTED, fontsize=9,
              bbox={"facecolor": "white", "edgecolor": "none", "pad": 2})
    axis.set_xlabel("Extra gym visits per week compared with placebo control", color=MUTED)
    axis.legend(loc="lower right", frameon=False, labelcolor=INK, fontsize=10)
    finish(figure, path, "Shrinkage pulls extreme results towards the average programme",
           "Weeks 1-4, regression-adjusted. Empirical-Bayes estimates allowing for the shared control group.",
           footer=0.025)


def plot_splits(splits: pd.DataFrame, path: Path) -> None:
    figure, axis = new_figure(9, 4.6)
    series = [("Raw estimate", splits["raw"] - splits["check"], GRAY),
              ("After shrinkage", splits["shrunk"] - splits["check"], BLUE)]
    values = np.concatenate([gap for _, gap, _ in series])
    bins = np.linspace(values.min(), values.max(), 46)
    for label, gap, color in series:
        axis.hist(gap, bins=bins, color=color, alpha=0.6, edgecolor="white", linewidth=0.6, label=label, zorder=2)
    clean(axis)
    axis.grid(axis="x", visible=False)
    axis.axvline(0, color=INK, linewidth=1, zorder=3)
    top = axis.get_ylim()[1] * 1.16
    axis.set_ylim(0, top)
    for (label, gap, _), align, offset in zip(series, ("left", "right"), (0.006, -0.006)):
        axis.vlines(gap.mean(), 0, top, color=INK, linewidth=1.2, linestyle=(0, (4, 3)), zorder=4)
        axis.text(gap.mean() + offset, top * 0.985, f"{label}\nmean {gap.mean():+.2f}", ha=align, va="top",
                  color=INK, fontsize=10, bbox={"facecolor": "white", "edgecolor": "none", "pad": 2}, zorder=5)
    axis.set_xlabel("Winner's estimate in the first half minus its result in the second half (visits per week)", color=MUTED)
    axis.set_ylabel(f"Splits (of {len(splits):,})", color=MUTED)
    axis.legend(loc="upper right", frameon=False, labelcolor=INK, fontsize=10)
    finish(figure, path, "The winning programme usually does worse when measured again",
           "Each split picks the best of 53 arms on one half of participants and re-measures it on the other half.",
           footer=0.06)
