"""Load configs/config.yaml and resolve project paths."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_config() -> dict:
    cfg = yaml.safe_load((ROOT / "configs" / "config.yaml").read_text())
    cfg["paths"] = {name: ROOT / path for name, path in cfg["paths"].items()}
    return cfg
