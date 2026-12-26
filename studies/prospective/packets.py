"""Create a fresh unscored queue without exposing model outcomes or policy choices."""

import argparse
import secrets
from pathlib import Path

from lab import ROOT, PINS, store, require
from design import SPECS
from measure import verify_selection


def packets(folder, dest):
    rows, selection = verify_selection(folder)
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    refs = {}
    for k, g in selection["gates"].items():
        if g["qualified"]:
            refs.setdefault(g["patch"], []).append(k)
    ids = list(refs)
    secrets.SystemRandom().shuffle(ids)
    mapping = {}
    for patch in ids:
        t = rows[refs[patch][0]]
        spec = SPECS[t["job"]]
        pin = PINS[spec.repo]
        token = secrets.token_hex(10)
        mapping[token] = {"patch": patch, "sessions": refs[patch]}
        store(
            dest / "review" / (token + ".json"),
            {
                "case": token,
                "project": pin["repo"],
                "revision": pin["sha"],
                "request": spec.request,
                "change": t["diff"],
                "human": {
                    "outcome": None,
                    "requirement": None,
                    "witness": None,
                    "reason": None,
                    "uncertainty": None,
                },
            },
        )
    require(len(mapping) == len(refs), "review inventory")
    store(dest / "coordinator" / "mapping.json", mapping)
    print("Unreviewed distinct changes", len(mapping))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    packets(ROOT / "records", p.parse_args().destination)
