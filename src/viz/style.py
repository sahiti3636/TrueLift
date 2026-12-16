"""Shared look for every figure."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, DARK_BLUE, LIGHT_BLUE, GRAY = "#257de0", "#0f4a96", "#6aabf1", "#b0b0b0"


def new_figure(width: float, height: float, columns: int = 1):
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"]})
    return plt.subplots(1, columns, figsize=(width, height), facecolor="white")


def clean(axis) -> None:
    axis.grid(color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(colors=MUTED, length=0)
    axis.spines[:].set_visible(False)


def finish(figure, path: Path, title: str, note: str, footer: float) -> None:
    """Add title and footnote, reserving `footer` (share of height) for the note, then save."""
    figure.suptitle(title, x=0.01, ha="left", fontsize=14, fontweight="bold", color=INK)
    figure.text(0.01, 0.012, note, fontsize=9, color=MUTED)
    figure.tight_layout(rect=(0, footer, 1, 0.985))
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=160)
    plt.close(figure)
