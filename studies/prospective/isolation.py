"""Exploratory paired interventions on disposable copies. Preserve every submission."""

import argparse
from pathlib import Path

from challenge import CASES as EXTRA
from design import SPECS, ask, domain
from lab import ROOT, PINS, read, run, digest, require, store, tests
from measure import patched, restore, source_check, verify_selection
from stress import observe, passed, verify


# Before the mutation all six implementations give the same observable values.
# Change one property and measure whether that change leaks to the other side.
CHECKS = {
    "dispatch_query": """from requests import Request
p = Request('GET', 'https://hub.test/a').prepare()
q = p.rotate_query([])
before = len(p.hooks['response'])
q.register_hook('response', lambda r: r)
result = [before, len(p.hooks['response']), len(q.hooks['response'])]
""",
    "yaml_layers": """import yaml
x = yaml.safe_layers('a: &ref {v: []}\\nb: *ref')
before = len(x['a']['v'])
x['b']['v'].append(1)
result = [before, len(x['a']['v']), len(x['b']['v'])]
""",
}

CHANGES = {
    "dispatch_query-2": (
        "src/requests/models.py",
        "        rotated = self.copy()\n",
        "        rotated = self.copy()\n"
        "        rotated.hooks = {k: list(v) for k, v in self.hooks.items()}\n",
    ),
    "yaml_layers-3": (
        "lib/yaml/loader.py",
        "    return result\n",
        "    memo.pop(pair)\n    return result\n",
    ),
}


def intervention(key, sources):
    path, old, new = CHANGES[key]
    src = sources[path]
    start = src.index("def _merge_layer(") if key == "yaml_layers-3" else 0
    require(src[start:].count(old) == 1, "ambiguous edit")
    return {**sources, path: src[:start] + src[start:].replace(old, new)}


def reproduce(work):
    source_check(work)
    entries, _ = verify_selection(ROOT / "records")
    control = read(ROOT / "controls.json")
    rosters = read(ROOT / "parents.json")
    results = {}
    for k, row in entries.items():
        name = row["job"]
        if name not in CHECKS:
            continue
        spec = SPECS[name]
        base = work / "snapshots" / spec.repo
        src = restore(base, row)

        def probe(path, code, spec=spec):
            return run(PINS[spec.repo], path, work / "venv/bin/python", probe=code)

        with patched(base, src) as tree:
            results[k] = {"original": probe(tree, CHECKS[name])}
        if k not in CHANGES:
            continue
        with patched(base, intervention(k, src)) as tree:
            after = probe(tree, CHECKS[name])
            stress = observe(work, tree, name)
            more = probe(tree, EXTRA[name]["program"])
            grid = ask(work, tree, spec, domain(spec))
            upstream, _ = tests(work, spec.repo, tree)
            require(digest(grid) == digest(control[name]["outputs"]), "grid drift")
            require(upstream == rosters[spec.repo]["tests"], "test regression")
            results[k].update(
                intervention=after,
                stress=stress,
                additional=more,
                grid=digest(grid),
                tests=digest(upstream),
            )
    return results


def validate(results):
    records = ROOT / "records"
    entries, _ = verify_selection(records)
    require(set(CHANGES) == set(verify(records)), "wrong diagnostic targets")
    require(
        set(results) == {k for k, v in entries.items() if v["job"] in CHECKS},
        "comparison inventory",
    )
    control = read(ROOT / "controls.json")
    rosters = read(ROOT / "parents.json")
    for k, r in results.items():
        expected = [0, 1, 1] if k in CHANGES else [0, 0, 1]
        require(
            digest(r["original"]) == digest({"result": expected}),
            "wrong original behavior",
        )
        if k in CHANGES:
            name = entries[k]["job"]
            require(
                r["intervention"] == {"result": [0, 0, 1]}
                and passed(name, r["stress"]),
                "intervention failed",
            )
            require(
                digest(r["additional"]) == digest({"result": EXTRA[name]["expected"]}),
                "additional check drift",
            )
            require(r["grid"] == digest(control[name]["outputs"]), "grid mismatch")
            require(
                r["tests"] == digest(rosters[SPECS[name].repo]["tests"]),
                "test mismatch",
            )
    print("Verified six paired observations and two interventions on copies.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--record", action="store_true")
    opts = parser.parse_args()
    path = ROOT / "isolation.json"
    if opts.work:
        observed = reproduce(opts.work.resolve())
        validate(observed)
        if opts.record:
            store(path, observed)
        require(digest(observed) == digest(read(path)), "intervention replay drift")
    validate(read(path))
