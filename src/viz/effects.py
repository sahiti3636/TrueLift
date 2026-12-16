"""Phase 2 figures."""

from pathlib import Path

import numpy as np
import pandas as pd

from src.viz.style import BLUE, DARK_BLUE, GRAY, GRID, INK, LIGHT_BLUE, MUTED, clean, finish, new_figure


def plot_forest(table: pd.DataFrame, alpha: float, path: Path) -> None:
    table = table.sort_values("estimate", ignore_index=True)
    passes_holm, passes_bh = table["p_holm"] < alpha, table["p_bh"] < alpha
    groups = [
        ("Passes Holm and BH", DARK_BLUE, passes_holm),
        ("Passes BH only", LIGHT_BLUE, passes_bh & ~passes_holm),
        ("Passes neither", GRAY, ~passes_bh),
    ]
    figure, axis = new_figure(10, 13)
    for label, color, member in groups:
        rows = table[member]
        if rows.empty:
            continue
        axis.hlines(rows.index, rows["ci_low"], rows["ci_high"], color=color, linewidth=2, zorder=2)
        axis.scatter(rows["estimate"], rows.index, s=48, color=color, edgecolor="white", linewidth=1.2,
                     zorder=3, label=f"{label} ({len(rows)})")
    clean(axis)
    axis.grid(axis="y", visible=False)
    axis.axvline(0, color=MUTED, linewidth=1, zorder=1)
    axis.set_yticks(table.index, table["arm"], fontsize=8.5, color=INK)
    axis.set_ylim(-0.8, len(table) - 0.2)
    axis.set_xlabel("Extra gym visits per week compared with placebo control", color=MUTED)
    axis.legend(loc="lower right", frameon=True, facecolor="white", edgecolor=GRID, labelcolor=INK, fontsize=9)
    finish(figure, path, "Effect of each programme on weekly gym visits, weeks 1-4",
           "Regression-adjusted estimates with 95% confidence intervals, not corrected for picking winners. "
           "BH and Holm account for 53 tests.", footer=0.025)


def plot_variance_reduction(reduction: pd.DataFrame, path: Path) -> None:
    figure, axis = new_figure(8.5, 3.6)
    rng = np.random.default_rng(0)
    for row, name in enumerate(reduction.columns[::-1]):
        values = reduction[name] * 100
        axis.scatter(values, row + rng.uniform(-0.16, 0.16, len(values)), s=42, color=BLUE, alpha=0.55,
                     edgecolor="white", linewidth=0.8, zorder=2)
        median = values.median()
        axis.vlines(median, row - 0.28, row + 0.28, color=INK, linewidth=2, zorder=3)
        axis.text(median, row + 0.32, f"median {median:.0f}%", ha="center", va="bottom", color=INK, fontsize=10)
    clean(axis)
    axis.grid(axis="y", visible=False)
    axis.set_yticks(range(len(reduction.columns)), reduction.columns[::-1], color=INK, fontsize=10)
    axis.set_ylim(-0.5, len(reduction.columns) - 0.35)
    axis.set_xlabel("Variance removed compared with difference in means (%)", color=MUTED)
    finish(figure, path, "Using pre-programme visits makes every estimate sharper",
           "Each dot is one of the 53 arms. Vertical position within a row has no meaning.", footer=0.08)
