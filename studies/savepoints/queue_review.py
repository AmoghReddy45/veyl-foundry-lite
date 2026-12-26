"""Create unscored randomized packets and a private coordinator key."""

import argparse
from pathlib import Path
from secrets import SystemRandom, token_hex

from parents import ROOT, PINS, store, require
from run_trial import TASKS
from evaluate_history import locked


def prepare(dest):
    rows, selection, unique = locked(ROOT / "records")
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    keys = list(unique)
    SystemRandom().shuffle(keys)
    lookup = {}
    for sha in keys:
        t = unique[sha]
        n = t["job"]
        case = token_hex(12)
        lookup[case] = {
            "patch": sha,
            "sessions": [k for k, v in selection["gates"].items() if v["patch"] == sha],
        }
        store(
            dest / "review" / (case + ".json"),
            {
                "case": case,
                "source": PINS[n]["repo"],
                "revision": PINS[n]["sha"],
                "request": TASKS[n]["request"],
                "example": TASKS[n]["public"],
                "diff": t["diff"],
                "review": {
                    "verdict": None,
                    "requirement": None,
                    "witness": None,
                    "justification": None,
                    "uncertainty": None,
                },
            },
        )
    require(len(lookup) == len(unique), "incomplete queue")
    store(dest / "coordinator/key.json", lookup)
    print(len(lookup), "distinct unscored packets. Keep the coordinator key private.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    prepare(p.parse_args().destination)
