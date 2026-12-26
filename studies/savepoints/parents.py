"""Reuse the pinned checkout and restricted worker code from the prospective trial."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent / "prospective"
sys.path.insert(0, str(PREV))
import lab
from lab import (
    read,
    digest as digest,
    store as store,
    require,
    run as run,
    PRIOR as PRIOR,
)

PINS = read(ROOT / "pins.json")
MODULES = {
    **{n: v for n, v in lab.MODULES.items() if n in PINS},
    "click": "tests/test_commands.py tests/test_options.py",
    "rich": "tests/test_text.py tests/test_cells.py",
}
# The preceding study's module holds source pins and module rosters globally.
# Configure the imported helper only in this process, leaving its files intact.
lab.PINS = PINS
lab.MODULES = MODULES
lab.ROOT = ROOT


def sources(work):
    baseline = read(ROOT / "parents.json")
    require(set(baseline) == set(PINS), "incomplete parents")
    for n, row in baseline.items():
        require(
            lab.snapshot_digest(work / "snapshots" / n) == row["source"],
            "parent drift " + n,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    lab.prepare(args.work.resolve(), args.record)
    sources(args.work.resolve())
