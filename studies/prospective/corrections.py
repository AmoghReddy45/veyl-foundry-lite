"""Versioned corrections to five reference adapters, never used for primary grading."""

import argparse
import inspect
from pathlib import Path

from challenge import CASES as EXTRA
from design import SPECS, domain, runner
from lab import PINS, ROOT, digest, read, require, run, store
from measure import source_check
from reference_check import no_alias
from stress import CASES, program, verify

REPAIRS = {
    "config_promotion": (
        "del a[k]\n            b[k] = val",
        r"""del a[k]
            if "\n" not in val.trivia.trail:
                val.trivia.trail += "\n"
            b[k] = val""",
    ),
    "dispatch_query": (
        "obj = self.copy()",
        """obj = self.copy()
        obj.hooks = {key: list(callbacks) for key, callbacks in self.hooks.items()}""",
    ),
    "release_train": (
        """parts = (cur.prerelease or "").split(".")""",
        """parts = (cur.prerelease or "").rsplit(".", 1)""",
    ),
    "retry_ledger": (
        """delay = min(
                limit, int(text) if text.isascii() and text.isdecimal() else 2**n
            )""",
        """if text.isascii() and text.isdecimal():
                digits = text.lstrip("0") or "0"
                ceiling = str(limit)
                delay = limit if (len(digits), digits) >= (len(ceiling), ceiling) else int(digits)
            else:
                delay = min(limit, 2**n)""",
    ),
    "yaml_manifest": (
        "data = dict(defaults or {})",
        """data = dict(defaults or {})
        data.pop("_carry", None)""",
    ),
}


def revise(name, code):
    old, new = REPAIRS[name]
    require(code.count(old) == 1, "reference source drift " + name)
    code = code.replace(old, new)
    return no_alias(code) if name == "yaml_manifest" else code


def cases(name):
    return {
        "additional": (EXTRA[name]["program"], EXTRA[name]["expected"]),
        "stress": (program(name), CASES[name][1]),
    }


def check(work):
    source_check(work)
    grid = read(ROOT / "controls.json")
    rows = {}
    for name, spec in SPECS.items():

        def measure(source, spec=spec):
            return run(
                PINS[spec.repo],
                work / "snapshots" / spec.repo,
                work / "venv/bin/python",
                probe=source,
            )

        if name in REPAIRS:
            test = revise(name, runner(spec, domain(spec), control=True))
            actual = measure(test)
            require(
                digest(actual) == digest({"result": grid[name]["outputs"]}),
                "original cases changed " + name,
            )
        source = inspect.getsource(spec.install)
        if name in REPAIRS:
            source = revise(name, source)
        rows[name] = {"adapter": digest(source)}
        for k, (body, expected) in cases(name).items():
            outcome = measure(source + "\ninstall()\n" + body)
            require(
                digest(outcome) == digest({"result": expected}),
                "revised reference mismatch "
                + name
                + " "
                + k
                + " "
                + str(outcome)[:180],
            )
            rows[name][k] = outcome
    return rows


def compare(records):
    # Count candidate comparisons where literal matching and mechanically
    # comparing to the frozen adapter would give different answers.
    verify(records)
    gates = read(records / "selection.json")["gates"]
    counts = {}
    for kind, source, path in [
        ("additional", "challenge-controls.json", records / "challenge-results.json"),
        ("stress", "stress-controls.json", ROOT / "stress-results.json"),
    ]:
        ref = read(ROOT / source)
        if kind == "stress":
            ref = ref["cases"]
        responses = read(path)["outcomes"]
        stats = {
            "reference_differences": [],
            "missing_answers": [],
            "would_reject": [],
            "would_accept": [],
        }
        for name in SPECS:
            key = {"result": cases(name)[kind][1]}
            actual = ref[name]["reference"]
            if digest(key) == digest(actual):
                continue
            stats["reference_differences"].append(name)
            for k, g in gates.items():
                if g["task"] != name or not g["qualified"]:
                    continue
                value = responses[g["patch"]]
                if "error" in actual:
                    stats["missing_answers"].append(k)
                elif digest(actual) == digest(value):
                    stats["would_accept"].append(k)
                elif digest(key) == digest(value):
                    stats["would_reject"].append(k)
        counts[kind] = stats
    return counts


def validate():
    path = ROOT / "corrections.json"
    evidence = read(path)
    rows = evidence["observations"]
    require(set(rows) == set(SPECS), "reference roster")
    for name, spec in SPECS.items():
        code = inspect.getsource(spec.install)
        if name in REPAIRS:
            code = revise(name, code)
        require(digest(code) == rows[name]["adapter"], "revision drift")
        for k, (_, expected) in cases(name).items():
            require(
                digest(rows[name][k]) == digest({"result": expected}),
                "contract check drift",
            )
    report = compare(ROOT / "records")
    require(evidence["diagnostic"] == report, "counterfactual drift")
    require(
        set(REPAIRS) == set(report["stress"]["reference_differences"]),
        "target mismatch",
    )
    print(
        "Verified 48 additional expected responses. Grid cases in the five revised adapters",
        sum(len(domain(SPECS[n])) for n in REPAIRS),
    )
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path)
    parser.add_argument("--record", action="store_true")
    opts = parser.parse_args()
    if opts.work:
        output = {
            "observations": check(opts.work.resolve()),
            "diagnostic": compare(ROOT / "records"),
        }
        path = ROOT / "corrections.json"
        if opts.record:
            store(path, output)
        require(digest(output) == digest(read(path)), "replay drift")
    validate()
