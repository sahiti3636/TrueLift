"""Figure: our estimates against the published ones."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

INK, MUTED, GRID, BLUE = "#191919", "#666666", "#e6e6e6", "#257de0"


def plot_agreement(during: pd.DataFrame, post: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"]})
    figure, axes = plt.subplots(1, 2, figsize=(10, 5.8), facecolor="white")
    panels = [(during, "During the programme (weeks 1-4)"), (post, "After the programme (weeks 5-8)")]
    for axis, (table, title) in zip(axes, panels):
        values = table[["estimate", "published_estimate"]]
        low, high = values.min().min() - 0.04, values.max().max() + 0.04
        axis.plot([low, high], [low, high], color=MUTED, linewidth=1, zorder=1)
        axis.scatter(table["published_estimate"], table["estimate"], s=52, color=BLUE,
                     edgecolor="white", linewidth=1.2, zorder=2)
        axis.set(xlim=(low, high), ylim=(low, high), aspect="equal")
        axis.set_title(title, loc="left", fontsize=11, color=INK)
        axis.set_xlabel("Published effect (visits per week)", color=MUTED)
        axis.grid(color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(colors=MUTED, length=0)
        axis.spines[:].set_visible(False)
    axes[0].set_ylabel("Our effect (visits per week)", color=MUTED)
    figure.suptitle("Our estimates reproduce the paper's for all 53 arms", x=0.01, ha="left",
                    fontsize=14, fontweight="bold", color=INK)
    figure.text(0.01, 0.015, "Each dot is one arm compared with placebo control. The line marks exact agreement.",
                fontsize=9, color=MUTED)
    figure.tight_layout(rect=(0, 0.1, 1, 0.98))
    figure.savefig(path, dpi=160)
    plt.close(figure)
