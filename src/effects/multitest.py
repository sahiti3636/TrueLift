"""Multiple-testing corrections as adjusted p-values."""

import numpy as np
import pandas as pd


def holm(p: pd.Series) -> pd.Series:
    """Holm step-down: controls the chance of any false positive."""
    ordered = p.sort_values()
    factor = np.arange(len(p), 0, -1)
    return (ordered * factor).cummax().clip(upper=1).reindex(p.index)


def benjamini_hochberg(p: pd.Series) -> pd.Series:
    """Benjamini-Hochberg step-up: controls the expected share of false positives among the wins."""
    ordered = p.sort_values(ascending=False)
    factor = len(p) / np.arange(len(p), 0, -1)
    return (ordered * factor).cummin().clip(upper=1).reindex(p.index)
