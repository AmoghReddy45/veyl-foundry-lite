"""Post-ceiling diagnostic. Isolate the new exercises from the prospective record."""

import argparse
import inspect
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from design import SPECS
from lab import ROOT, PINS, digest, run, read, store, require
from measure import source_check, verify_selection, restore, patched, representative
from stress_cases import CASES


def program(name):
    src = inspect.getsource(CASES[name][0])
    return src[src.index("def " + name + "(") :] + "\nresult=" + name + "()\n"


def inputs():
    return {
        "code": {
            f: digest((ROOT / f).read_bytes())
            for f in ["stress.py", "stress_cases.py", "STRESS.md"]
        },
        "prospective_manifest": digest((ROOT / "records/manifest.json").read_bytes()),
    }


def observe(work, tree, name, reference=False):
    spec = SPECS[name]
    setup = inspect.getsource(spec.install) + "\ninstall()\n" if reference else ""
    result = run(
        PINS[spec.repo], tree, work / "venv/bin/python", probe=setup + program(name)
    )
    return {"error": result["error"].split(":")[0]} if "error" in result else result


def passed(name, observed):
    return digest(observed) == digest({"result": CASES[name][1]})


def controls(work):
    def one(n):
        tree = work / "snapshots" / SPECS[n].repo
        parent = observe(work, tree, n)
        require(not passed(n, parent), "parent unexpectedly passed " + n)
        return {"parent": parent, "reference": observe(work, tree, n, True)}

    with ThreadPoolExecutor(3) as pool:
        rows = dict(zip(SPECS, pool.map(one, SPECS), strict=True))
    return {"inputs": inputs(), "cases": rows}


def run_candidates(work, records):
    entries, selection = verify_selection(records)
    unique = representative(entries, selection)

    def grade(t):
        name = t["job"]
        tree = work / "snapshots" / SPECS[name].repo
        with patched(tree, restore(tree, t)) as path:
            return observe(work, path, name)

    with ThreadPoolExecutor(3) as pool:
        rows = dict(zip(unique, pool.map(grade, unique.values()), strict=True))
    return {"controls": digest(read(ROOT / "stress-controls.json")), "outcomes": rows}


def verify(records):
    frozen = read(ROOT / "stress-controls.json")
    require(set(CASES) == set(SPECS) == set(frozen["cases"]), "missing exercise")
    require(inputs() == frozen["inputs"], "stress design drift")
    for name, row in frozen["cases"].items():
        require(not passed(name, row["parent"]), "parent accepted")
    report = read(ROOT / "stress-results.json")
    require(digest(frozen) == report["controls"], "stress controls drift")
    entries, selection = verify_selection(records)
    require(
        set(report["outcomes"]) == set(representative(entries, selection)),
        "missing outcomes",
    )
    failures = {}
    for k, g in selection["gates"].items():
        if g["qualified"]:
            value = report["outcomes"][g["patch"]]
            if not passed(g["task"], value):
                failures[k] = value
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--controls", action="store_true")
    opts = parser.parse_args()
    records = ROOT / "records"
    if opts.work:
        work = opts.work.resolve()
        source_check(work)
        observed = controls(work)
        path = ROOT / "stress-controls.json"
        if opts.record and opts.controls:
            store(path, observed)
        require(digest(observed) == digest(read(path)), "stress control drift")
        for k, x in observed["cases"].items():
            if not passed(k, x["reference"]):
                print("Reference discrepancy", k, x["reference"])
        if not opts.controls:
            results = run_candidates(work, records)
            path = ROOT / "stress-results.json"
            if opts.record:
                store(path, results)
            require(digest(results) == digest(read(path)), "stress replay drift")
    if not opts.controls:
        failures = verify(records)
        for k, v in failures.items():
            print(k, v)
        print("Exploratory mismatches", len(failures))
