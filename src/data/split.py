"""Create the locked training/evaluation split used in Phases 4-5.

Stratified by arm x cohort. The first run records a fingerprint in results/split_summary.json;
later runs fail if the split would change. Run: python -m src.data.split
"""

import hashlib
import json

import numpy as np
import pandas as pd

from src.config import load_config


def make_split(people: pd.DataFrame, evaluation_share: float, seed: int) -> pd.Series:
    """Assign each participant to "train" or "evaluation", indexed by participant_id.

    When a cell does not divide evenly, the leftover person's side is drawn at random, so small
    cells are not pushed systematically into one side.
    """
    rng = np.random.default_rng(seed)
    people = people.sort_values("participant_id")  # independent of input row order
    sides = {}
    for _, ids in people.groupby(["cohort", "arm"])["participant_id"]:
        target = len(ids) * evaluation_share
        n_evaluation = int(target) + int(rng.random() < target - int(target))
        shuffled = rng.permutation(ids.to_numpy())
        sides.update(dict.fromkeys(shuffled[:n_evaluation], "evaluation"))
        sides.update(dict.fromkeys(shuffled[n_evaluation:], "train"))
    return pd.Series(sides, name="split").rename_axis("participant_id").sort_index()


def fingerprint(split: pd.Series) -> str:
    lines = "\n".join(f"{person},{side}" for person, side in split.sort_index().items())
    return hashlib.sha256(lines.encode()).hexdigest()


def main() -> None:
    cfg = load_config()
    people = pd.read_parquet(cfg["paths"]["participants"])
    split = make_split(people, cfg["split"]["evaluation_share"], cfg["seed"])
    summary = {
        "seed": cfg["seed"],
        "evaluation_share": cfg["split"]["evaluation_share"],
        "n": {side: int(count) for side, count in split.value_counts().sort_index().items()},
        "sha256": fingerprint(split),
    }
    record = cfg["paths"]["results"] / "split_summary.json"
    if record.exists() and json.loads(record.read_text())["sha256"] != summary["sha256"]:
        raise RuntimeError("the locked split would change; see docs/analysis_plan.md before touching it")
    split.reset_index().to_parquet(cfg["paths"]["split"], index=False)
    record.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
