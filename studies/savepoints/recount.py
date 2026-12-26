"""A second route from serialized observations to the decision table.

Imports no trial code. Does not run patches or compare numbers to themselves.
The optional CLI check needs Foundry Lite installed, or the project root on
PYTHONPATH.
"""

import argparse
import csv
import hashlib
import itertools
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_text())


def wire(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()


def sha(data):
    return hashlib.sha256(wire(data)).hexdigest()


def check(condition, detail):
    if not condition:
        raise ValueError("recount disagrees on " + str(detail))


def close(a, b, name):
    if a is None or b is None:
        check(a is b, name)
    else:
        check(abs(float(a) - float(b)) < 1e-8, name)


def options(probes):
    # The score can be counted as all unordered pairs minus within-bin pairs.
    def count(row):
        cats = Counter(wire(item) if "value" in item else b"error" for item in row)
        return len(row) * (len(row) - 1) // 2 - sum(
            n * (n - 1) // 2 for n in cats.values()
        )

    divisions = [count(col) for col in zip(*probes, strict=True)]
    return [i for i, s in enumerate(divisions) if s == max(divisions)]


def reconstruct(folder):
    control = read(ROOT / "controls.json")
    parents = read(ROOT / "parents.json")
    receipt = read(ROOT / "receipt.json")
    selection = read(folder / "selection.json")
    design = read(ROOT / "design.json")
    check(
        sha(design) == receipt["design"] == read(ROOT / "commitment.json")["design"],
        "design",
    )
    check(sha(selection) == receipt["selection"], "selection")
    rows = {k: read(folder / "attempts" / (k + ".json")) for k in design["schedule"]}
    check(
        len(rows) == 30 and sha(rows) == receipt["attempts"] == selection["attempts"],
        "cohort",
    )
    # Extract anchors from the literal request table without importing modules.
    import ast

    program = ast.parse((ROOT / "requests_panel.py").read_text())
    (definition,) = [
        s.value
        for s in program.body
        if isinstance(s, ast.Assign) and s.targets[0].id == "SPECS"
    ]
    specs = ast.literal_eval(definition)
    check(
        Counter(t["job"] for t in rows.values()) == {n: 3 for n in specs}, "allocation"
    )
    eligible = defaultdict(list)
    for k, t in rows.items():
        n = t["job"]
        g = selection["gates"][k]
        qualified = bool(
            t["diff"]
            and not t["disallowed_changes"]
            and wire(g["visible"]) == wire({"result": specs[n][-1]})
        )
        check((g["status"] == "pass") == qualified, k)
        if qualified:
            key = sha([n, t["diff"]])
            check(key == g["patch"], k)
            eligible[n].append((k, key))
    check(sum(map(len, eligible.values())) == receipt["qualified"], "yield")
    details = {}
    for n, ids in eligible.items():
        expected = control[n]["reserved"]["expected"]
        check(len(expected) == 252, n)
        for k, key in ids:
            actual = read(folder / "audit" / (key + ".json"))
            check(n == actual["name"], "parent")
            tests = parents[n]["tests"].copy()
            for failure in actual["failures"]:
                check(tests[failure] == "passed", failure)
                tests[failure] = "failed"
            check(sha(tests) == actual["events"], "upstream roster")
            checks = [
                wire(a) == wire(b)
                for a, b in zip(expected, actual["outcomes"], strict=True)
            ]
            details[k] = (all(checks), not actual["failures"])
    return eligible, details, selection, control


def recount(folder, cli=False):
    eligible, details, sel, control = reconstruct(folder)
    summary = read(folder / "results.json")["comparisons"]
    with (folder / "paired.csv").open() as stream:
        table = list(csv.DictReader(stream))
    csv_rows = {r["case"]: r for r in table}
    check(len(table) == len(csv_rows) == len(details), "pair table completeness")
    for mode in ("primary", "unique", "combined"):
        report = summary[mode]
        signs = []
        differences = []
        total = hits = 0
        for n, ids in sorted(eligible.items()):
            if mode == "unique":
                ids = [(k, key) for key, k in {key: k for k, key in ids}.items()]
            rows = [sel["observations"][key] for _, key in ids]
            opts = {s: options([obs[s] for obs in rows]) for s in ("fresh", "retained")}
            if mode != "unique":
                check(opts == sel["plans"][n], "selection " + n)
            results = {False: Counter(), True: Counter()}
            for (k, key), row in zip(ids, rows, strict=True):
                success, reg = details[k]
                truth = success and (reg or mode != "combined")
                hits += int(truth)
                total += 1
                methods = {"visible": 1, "regression": int(reg)}
                for side, indices in opts.items():
                    pool = control[n]["probe"]["expected"]
                    bits = [
                        wire(e) == wire({"value": target[side]})
                        for e, target in zip(row[side], pool, strict=True)
                    ]
                    methods[side] = int(bits[0])
                    methods["all_" + side] = int(all(bits))
                    methods["random_" + side] = Fraction(sum(bits), 6)
                    methods["disagreement_" + side] = Fraction(
                        sum(bits[j] for j in indices), len(indices)
                    )
                methods["all_both"] = methods["all_fresh"] and methods["all_retained"]
                if mode == "primary":
                    record = csv_rows[k]
                    check(
                        record["repository"] == n
                        and record["audit"] == ("pass" if truth else "fail"),
                        k,
                    )
                    check(
                        all(Fraction(record[m]) == p for m, p in methods.items()),
                        "method " + k,
                    )
                results[truth].update(methods)
            block = report["by_repository"][n]
            for m, data in block["methods"].items():
                close(data["wrong"], results[False][m], m)
                close(data["kept"], results[True][m], m)
            diff = Fraction(
                results[False]["fresh"] - results[False]["retained"], len(ids)
            )
            close(diff, report["deltas"][n], n)
            differences.append(diff)
            if diff:
                signs.append(1 if diff > 0 else -1)
        check((total, hits) == (report["n"], report["passes"]), "counts")
        close(
            mean(differences) if differences else None,
            report["test"]["delta"],
            "effect",
        )
        exact = mean(
            abs(sum(s)) >= abs(sum(signs))
            for s in itertools.product([-1, 1], repeat=len(signs))
        )
        close(exact, report["test"]["p"], "sign test")
    print(
        "Independent JSON reconstruction matched the observations, choices, decisions and signs in all three analyses."
    )
    if cli and table:
        from foundry_lite.paired import compare

        base = summary["primary"]
        for name, expected in base["methods"].items():
            if name == "fresh":
                continue
            result = compare(folder / "paired.csv", "fresh", name)
            for key, c in [("wrong_on_labeled", "wrong"), ("kept_on_labeled", "kept")]:
                close(result["strategies"][name][key], expected[c], name)
            close(
                result["wrong_approval_reduction"],
                base["methods"]["fresh"]["macro_wrong"] - expected["macro_wrong"],
                name,
            )
            close(
                result["retained_pass_change"],
                expected["macro_kept"] - base["methods"]["fresh"]["macro_kept"],
                name,
            )
            if name == "retained" and result["inference"]["sign_p"] is not None:
                close(result["inference"]["sign_p"], base["test"]["p"], "CLI sign")
                if result["inference"]["bootstrap95"]:
                    for a, b in zip(
                        result["inference"]["bootstrap95"],
                        base["test"]["interval"],
                        strict=True,
                    ):
                        close(a, b, "CLI interval")
        pending = compare(folder / "unreviewed.csv", "fresh", "retained")
        check(
            pending["labels"]["pending"] == len(table) and pending["inference"] is None,
            "pending human review",
        )
        print("CLI cross-checks matched. No pending cases counted as human labels.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, nargs="?", default=ROOT / "records")
    p.add_argument("--cli", action="store_true")
    args = p.parse_args()
    recount(args.folder, args.cli)
