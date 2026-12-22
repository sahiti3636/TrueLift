"""Regenerate every result, in order. Same steps as `make all`.

Run: python -m src.pipeline            (all steps)
     python -m src.pipeline winners    (one step and everything after it)
"""

import importlib
import sys
import time

STEPS = [
    ("data", ["src.data.download", "src.data.load"]),
    ("audit", ["src.data.checks"]),
    ("replicate", ["src.effects.replicate"]),
    ("split", ["src.data.split"]),
    ("design", ["src.effects.design"]),
    ("effects", ["src.effects.estimate", "src.effects.ranking_check"]),
    ("winners", ["src.winners.analyse"]),
    ("hte", ["src.hte.analyse"]),
    ("policy", ["src.policy.analyse"]),
    ("longterm", ["src.longterm.analyse"]),
    ("notebooks", ["src.notebooks"]),
    ("dashboard", ["src.dashboard"]),
]


def main(start: str | None = None) -> None:
    names = [name for name, _ in STEPS]
    if start is not None and start not in names:
        raise SystemExit(f"unknown step {start!r}; choose from {', '.join(names)}")
    for name, modules in STEPS[names.index(start) if start else 0:]:
        for module in modules:
            began = time.time()
            print(f"== {name}: {module}", flush=True)
            importlib.import_module(module).main()
            print(f"   done in {time.time() - began:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
