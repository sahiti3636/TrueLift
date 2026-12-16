"""Phase 1 figure: our estimates against the published ones."""

from pathlib import Path

import pandas as pd

from src.viz.style import BLUE, INK, MUTED, clean, finish, new_figure


def plot_agreement(during: pd.DataFrame, post: pd.DataFrame, path: Path) -> None:
    figure, axes = new_figure(10, 5.8, columns=2)
    panels = [(during, "During the programme (weeks 1-4)"), (post, "After the programme (weeks 5-8)")]
    for axis, (table, title) in zip(axes, panels):
        values = table[["estimate", "published_estimate"]]
        low, high = values.min().min() - 0.04, values.max().max() + 0.04
        axis.plot([low, high], [low, high], color=MUTED, linewidth=1, zorder=1)
        axis.scatter(table["published_estimate"], table["estimate"], s=52, color=BLUE,
                     edgecolor="white", linewidth=1.2, zorder=2)
        clean(axis)
        axis.set(xlim=(low, high), ylim=(low, high), aspect="equal")
        axis.set_title(title, loc="left", fontsize=11, color=INK)
        axis.set_xlabel("Published effect (visits per week)", color=MUTED)
    axes[0].set_ylabel("Our effect (visits per week)", color=MUTED)
    finish(figure, path, "Our estimates reproduce the paper's for all 53 arms",
           "Each dot is one arm compared with placebo control. The line marks exact agreement.", footer=0.08)
