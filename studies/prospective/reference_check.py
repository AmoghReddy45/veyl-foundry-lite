"""Versioned no-alias diagnostic. The frozen reference and primary labels stay intact."""

import argparse
import inspect
from pathlib import Path

from challenge import CASES, matched
from design import SPECS, domain, runner
from lab import ROOT, PINS, digest, read, require, run, store


def no_alias(source):
    old = (
        "return yaml.safe_dump_all(docs, stream, explicit_start=True, sort_keys=False)"
    )
    new = """class Plain(yaml.SafeDumper):
            def ignore_aliases(self, data):
                return True
        return yaml.dump_all(docs, stream, Dumper=Plain, explicit_start=True, sort_keys=False)"""
    require(source.count(old) == 1, "reference changed")
    return source.replace(old, new)


def check(work):
    name = "yaml_manifest"
    spec = SPECS[name]

    def measure(code):
        return run(
            PINS[spec.repo],
            work / "snapshots" / spec.repo,
            work / "venv/bin/python",
            probe=no_alias(code),
        )

    cases = domain(spec)
    result = measure(runner(spec, cases, control=True))
    original = read(ROOT / "controls.json")[name]["outputs"]
    require(digest(result["result"]) == digest(original), "frozen grid differs")
    revised = measure(
        inspect.getsource(spec.install) + "\ninstall()\n" + CASES[name]["program"]
    )
    old = read(ROOT / "challenge-controls.json")[name]["reference"]
    require(not matched(name, old) and matched(name, revised), "counterfactual failed")
    return {
        "before": old,
        "after": revised,
        "unchanged_cases": len(cases),
        "grid": digest(original),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    evidence = check(args.work.resolve())
    path = ROOT / "reference-check.json"
    if args.record:
        store(path, evidence)
    require(read(path) == evidence, "reference check drift")
    print("Verified the no-alias correction and all original manifest cases.")
