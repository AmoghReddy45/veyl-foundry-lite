"""Pre-outcome task controls, question indexing and concealed audit allocation."""

import argparse
import inspect
import itertools
import re
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path

from lab import ROOT, PINS, digest, read, require, run, store

N_AUDIT = 24
REPEATS = 3
SPECS = {
    p.stem: import_module("specs." + p.stem)
    for p in sorted((ROOT / "specs").glob("*.py"))
}


def domain(spec):
    values = [list(x) for x in itertools.product(*spec.axes)]
    require(
        len(values) >= 40 and len({digest(v) for v in values}) == len(values),
        "insufficient or duplicate scenarios",
    )
    return values


def indices(name, nonce=None):
    spec = SPECS[name]
    coords, _ = read(ROOT / "boundaries.json")[name]
    boundary = [axis[i] for axis, i in zip(spec.axes, coords, strict=True)]
    cases = domain(spec)
    edge = cases.index(boundary)
    require(edge != 0, "public repeated")
    ids = sorted(
        set(range(1, len(cases))) - {edge}, key=lambda i: digest(["pool", name, i])
    )
    if nonce is None:
        return [edge] + ids[:5]
    return sorted(ids[5:], key=lambda i: digest([nonce, name, i]))[:N_AUDIT]


def runner(spec, cases, control=False, mutant=False):
    prelude = ""
    if control:
        prelude = inspect.getsource(spec.install) + "\ninstall()\n"
        if mutant:
            old, new = spec.mutation
            pattern = r"\s*".join(
                re.escape(ch)
                for ch in old.replace(chr(39), chr(34))
                if not ch.isspace()
            )
            prelude, count = re.subn(pattern, lambda _: new, prelude)
            require(count == 1, "mutation failed " + old + " " + str(count))
    return (
        prelude
        + inspect.getsource(spec.exercise)
        + f"""
result=[]
for case in {cases!r}:
    try:
        result.append({{"result":exercise(case)}})
    except Exception as exc:
        result.append({{"error":type(exc).__name__}})
"""
    )


def ask(work, tree, spec, cases, control=False, mutant=False):
    response = run(
        PINS[spec.repo],
        tree,
        work / "venv/bin/python",
        probe=runner(spec, cases, control, mutant),
    )
    if "error" in response:
        if control:
            raise RuntimeError(str(response))
        return [{"error": response["error"].split(":")[0]}] * len(cases)
    require(len(response["result"]) == len(cases), "incomplete measurement")
    return response["result"]


def control(work, name):
    spec = SPECS[name]
    tree = work / "snapshots" / spec.repo
    all_cases = domain(spec)
    parent = ask(work, tree, spec, all_cases)
    truth = ask(work, tree, spec, all_cases, True)
    mutant = ask(work, tree, spec, all_cases, True, True)
    require(
        all("result" in r for r in truth),
        "reference exception "
        + str(next((r for r in truth if "result" not in r), None)),
    )
    require(
        digest(truth[0]["result"]) == digest(spec.anchor),
        "unexpected visible outcome " + str(truth[0]),
    )
    require(
        digest(parent[0]) != digest(truth[0]),
        "unchanged parent passed the visible gate",
    )
    bad = [
        i
        for i, (m, t) in enumerate(zip(mutant, truth, strict=True))
        if digest(m) != digest(t)
    ]
    require(
        bad and 0 not in bad,
        "mutant has to pass public but fail elsewhere " + str(bad[:4]),
    )
    require(set(bad) - set(indices(name)), "mutant fails only probes")
    print(name, len(all_cases), "cases,", len(bad), "mutation witnesses", flush=True)
    return {
        "outputs": truth,
        "parent": digest(parent),
        "mutant": digest(mutant),
        "witnesses": bad,
        "pool": indices(name),
    }


def visible(name):
    spec = SPECS[name]
    return {
        **PINS[spec.repo],
        "request": spec.request,
        "public": inspect.getsource(spec.exercise)
        + "\nresult=exercise("
        + repr(domain(spec)[0])
        + ")",
        "expected": spec.anchor,
    }


def controls(work, names):
    def one(name):
        try:
            return control(work, name)
        except Exception as e:
            print("ERROR", name, repr(e), flush=True)
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        result = dict(zip(names, pool.map(one, names), strict=True))
    require(all(result.values()), "invalid controls")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("names", nargs="*")
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    result = controls(args.work.resolve(), args.names or list(SPECS))
    if args.record:
        require(len(result) == 24, "incomplete tasks")
        store(ROOT / "controls.json", result)
    if (ROOT / "controls.json").exists():
        saved = read(ROOT / "controls.json")
        require(
            all(digest(v) == digest(saved[k]) for k, v in result.items()),
            "reference drift",
        )
