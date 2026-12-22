"""Phase 6 figure: effect during the programme against effect afterwards, raw and after shrinkage."""

from pathlib import Path

import textwrap

import numpy as np
import pandas as pd

from src.viz.style import BLUE, GRAY, INK, LIGHT_BLUE, MUTED, clean, finish, new_figure

PAPER_WINNER = "Bonus for Returning after Missed Workouts b"

# Label positions in points, per panel, chosen by looking at the figure. Other arms use (8, 6).
OFFSETS = [
    {PAPER_WINNER: (-12, 40), "Rigidity Rewarded a": (-10, 34), "Free Audiobook Provided": (10, 8)},
    {PAPER_WINNER: (-30, 45), "Rigidity Rewarded a": (15, -40), "Free Audiobook Provided": (20, 75)},
]


def plot_during_after(effects: pd.DataFrame, winner: str, summary: dict, path: Path) -> None:
    figure, axes = new_figure(14, 6.4, columns=2)
    labelled = list(dict.fromkeys([winner, summary["best_after_independent_model"], PAPER_WINNER,
                                   effects["after_estimate"].idxmax()]))
    panels = [
        ("Raw estimates", "during_estimate", "after_estimate",
         f"Rank correlation {summary['spearman_raw']:.2f}; noise alone gives "
         f"{summary['exploratory']['noise_only_spearman_mean']:.2f} on average"),
        ("Each period shrunk separately", "shrunk_during_alone_weeks_5_8", "shrunk_after_alone_weeks_5_8",
         f"True spread between arms after: SD {summary['exploratory']['spread_after_alone_tau']:.3f} "
         f"(95% CI {summary['exploratory']['spread_after_alone_tau_95'][0]:.2f} to "
         f"{summary['exploratory']['spread_after_alone_tau_95'][1]:.2f})"),
    ]
    low = min(effects[[p[1] for p in panels] + [p[2] for p in panels]].min()) - 0.03
    high = max(effects[[p[1] for p in panels] + [p[2] for p in panels]].max()) + 0.03
    for panel, (axis, (title, x, y, subtitle)) in enumerate(zip(axes, panels)):
        clean(axis)
        axis.axhline(0, color=INK, linewidth=0.8)
        axis.axvline(0, color=INK, linewidth=0.8)
        axis.plot([low, high], [low, high], color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
        axis.text(high - 0.06, high, "same effect\nafter as during", ha="right", va="top", color=MUTED, fontsize=8.5)
        others = effects.drop(index=labelled)
        axis.scatter(others[x], others[y], s=30, color=GRAY, edgecolor="white", linewidth=0.6, zorder=3)
        axis.scatter(effects.loc[labelled, x], effects.loc[labelled, y], s=48, color=BLUE, edgecolor="white",
                     linewidth=0.8, zorder=4)
        for arm in labelled:
            dx, dy = OFFSETS[panel].get(arm, (8, 6))
            axis.annotate(textwrap.fill(arm, 24), (effects.loc[arm, x], effects.loc[arm, y]), textcoords="offset points",
                          xytext=(dx, dy), ha="left" if dx >= 0 else "right", va="center", fontsize=8.5, color=INK,
                          zorder=5, bbox={"facecolor": "white", "edgecolor": "none", "pad": 1, "alpha": 0.85},
                          arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.7, "shrinkA": 0, "shrinkB": 3})
        axis.set_xlim(low, high)
        axis.set_ylim(low, high)
        axis.set_aspect("equal")
        axis.set_xlabel("Extra weekly visits during the programme (weeks 1-4)", color=MUTED)
        axis.set_title(f"{title}\n{subtitle}", loc="left", color=INK, fontsize=10.5)
    axes[0].set_ylabel("Extra weekly visits after it ends (weeks 5-8)", color=MUTED)
    finish(figure, path, "Effects largely vanish once incentives stop",
           "53 arms vs placebo control, regression-adjusted. Right: empirical-Bayes posterior means, each period "
           "shrunk on its own. Raw estimates in both periods share people, so their errors are correlated.",
           footer=0.05)
