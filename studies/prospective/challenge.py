"""Secondary API checks with explicit answers and new programs outside the grid."""

import argparse
import inspect
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lab import PINS, ROOT, digest, read, require, run, store
from design import SPECS
from measure import patched, restore, representative, verify_selection

CASES = read(ROOT / "challenge.json")


def examine(work, name, tree, reference=False):
    spec = SPECS[name]
    setup = inspect.getsource(spec.install) + "\ninstall()\n" if reference else ""
    raw = run(
        PINS[spec.repo],
        tree,
        work / "venv/bin/python",
        probe=setup + CASES[name]["program"],
    )
    if "error" in raw:
        return {"error": raw["error"].split(":")[0]}
    return raw


def matched(name, raw):
    return digest({"result": CASES[name]["expected"]}) == digest(raw)


def controls(work):
    require(set(CASES) == set(SPECS), "contract coverage")
    data = {}
    for n, spec in SPECS.items():
        tree = work / "snapshots" / spec.repo
        data[n] = {
            k: examine(work, n, tree, k == "reference") for k in ("parent", "reference")
        }
        require(not matched(n, data[n]["parent"]), "parent passed " + n)
        if not matched(n, data[n]["reference"]):
            print("Reference discrepancy", n, data[n]["reference"])
    return data


def run_checks(folder, work):
    entries, selection = verify_selection(folder)
    patches = representative(entries, selection)

    def one(row):
        name = row["job"]
        base = work / "snapshots" / SPECS[name].repo
        with patched(base, restore(base, row)) as tree:
            return examine(work, name, tree)

    with ThreadPoolExecutor(3) as pool:
        return dict(zip(patches, pool.map(one, patches.values()), strict=True))


def verify(folder):
    data = read(folder / "challenge-results.json")
    require(digest(CASES) == data["questions"], "contract question drift")
    require(
        data["controls"] == digest(read(ROOT / "challenge-controls.json")),
        "challenge control drift",
    )
    entries, selection = verify_selection(folder)
    require(
        set(data["outcomes"]) == set(representative(entries, selection)),
        "challenge inventory",
    )
    return {
        k: matched(g["task"], data["outcomes"][g["patch"]])
        for k, g in selection["gates"].items()
        if g["qualified"]
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    if args.work:
        work = args.work.resolve()
        ref = controls(work)
        if args.controls and args.record:
            store(ROOT / "challenge-controls.json", ref)
        require(
            digest(ref) == digest(read(ROOT / "challenge-controls.json")),
            "challenge reference drift",
        )
    if not args.controls:
        folder = (work if args.record else ROOT) / "records"
        if args.work:
            data = {
                "questions": digest(CASES),
                "controls": digest(ref),
                "outcomes": run_checks(folder, work),
            }
            if args.record:
                store(folder / "challenge-results.json", data)
            require(
                digest(data) == digest(read(folder / "challenge-results.json")),
                "challenge replay drift",
            )
        result = verify(folder)
        print("Additional API check", sum(result.values()), "/", len(result))
