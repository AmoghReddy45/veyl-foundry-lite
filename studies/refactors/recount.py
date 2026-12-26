"""Recount from serialized event data without importing the grading rules or CLI."""

import csv
import json
import math
from collections import defaultdict
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path

from corpus import panel

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def serial(v):
    return json.dumps(v, sort_keys=True, allow_nan=False)


def same(a, b):
    return serial(a) == serial(b)


def check(a, b):
    if a is None or b is None:
        good = a == b
    else:
        good = math.isclose(float(a), float(b), abs_tol=1e-11)
    if not good:
        raise ValueError((a, b))


def valid(source, item):
    if type(item) != list or len(item) != 2 or type(item[0]) != list:
        return False
    last = len(source)
    for edit in item[0][::-1]:
        if type(edit) != list or len(edit) != 3:
            return False
        l, r, text = edit
        if (
            type(l) != int
            or type(r) != int
            or not (0 <= l <= r <= last)
            or type(text) != str
        ):
            return False
        source = source[:l] + text + source[r:]
        last = l
    return source == item[1]


def sign(delta):
    rows = [1 if d > 0 else -1 for d in delta if d]
    if not rows:
        return None
    return Fraction(
        sum(
            abs(sum(draw)) >= abs(sum(rows))
            for draw in product([-1, 1], repeat=len(rows))
        ),
        2 ** len(rows),
    )


def spend(votes, options):
    sets = list(options)
    return Fraction(sum(all(votes[i] for i in indices) for indices in sets), len(sets))


def recount(folder):
    locked = read(folder / "selection.json")
    probes = locked["observations"]
    cases = panel()
    results = read(folder / "summary.json")["analysis"]
    projection = read(folder / "secondary.json")
    audit = {p.stem: read(p) for p in (folder / "audit").glob("*.json")}
    eligible = {k: r for k, r in locked["gates"].items() if r["status"] == "pass"}
    with (folder / "paired.csv").open() as f:
        paired = {r["case"]: r for r in csv.DictReader(f)}
    if set(eligible) != set(paired):
        raise ValueError("attempt inventory")
    for mode in ("primary", "lf", "text", "regression", "unique", "projection"):
        result = results[mode]
        entries = defaultdict(list)
        for k, r in eligible.items():
            n, h = r["name"], r["patch"]
            if mode != "unique" or h not in [sha for case, sha in entries[n]]:
                entries[n].append((k, h))
        counts = defaultdict(Fraction)
        rates = defaultdict(Fraction)
        changes = []
        true_count = 0
        for n, group in sorted(entries.items()):
            questions = cases[n]["probe"]
            longest = sorted(range(6), key=lambda j: -len(questions[j]["args"][0]))[0]
            scores = [
                sum(
                    not same(probes[a][j], probes[b][j])
                    for (_, a), (_, b) in combinations(group, 2)
                )
                for j in range(6)
            ]
            maximizers = [j for j, s in enumerate(scores) if s == max(scores)]
            if result["plans"][n] != {"scores": scores, "ties": maximizers}:
                raise ValueError("choice drift")
            delta = Fraction()
            for k, h in group:
                raw = audit[h]
                all_rows = list(zip(raw["outcomes"], cases[n]["reserved"], strict=True))
                if mode == "text":
                    ok = all(
                        type(v) == list and len(v) == 2 and v[1] == c["answer"][1]
                        for v, c in all_rows
                    )
                elif mode == "projection":
                    ok = set(projection[h]) == {"match"}
                else:
                    limit = 13 if mode == "lf" else 26
                    ok = all(same(v, c["answer"]) for v, c in all_rows[:limit])
                upstream = not raw["failures"]
                if mode == "regression":
                    ok = ok and upstream
                true_count += int(ok)
                good = [
                    same(item, c["answer"])
                    for item, c in zip(probes[h], questions, strict=True)
                ]
                decisions = {
                    "visible": 1,
                    "upstream": int(upstream),
                    "simple": int(good[0]),
                    "longest": int(good[longest]),
                    "coherence": int(
                        all(
                            valid(c["args"][0], item)
                            for item, c in zip(probes[h], questions, strict=True)
                        )
                    ),
                    "disagreement": spend(good, [(i,) for i in maximizers]),
                    "all_six": int(all(good)),
                    **{
                        "random_" + str(i): spend(good, combinations(range(6), i))
                        for i in range(1, 6)
                    },
                }
                key = "kept" if ok else "wrong"
                if mode == "primary":
                    if paired[k]["audit"] != ("pass" if ok else "fail"):
                        raise ValueError("audit label")
                    for m, v in decisions.items():
                        check(Fraction(paired[k][m]), v)
                for m, value in decisions.items():
                    counts[(m, key)] += value
                    rates[(m, key)] += Fraction(value, len(group) * len(entries))
                if not ok:
                    delta += decisions["longest"] - decisions["disagreement"]
            delta /= len(group)
            changes.append(delta)
            check(result["pair"]["by_repository"][n], delta)
        pair = result["pair"]
        check(true_count, pair["labels"]["pass"])
        check(sum(map(len, entries.values())), pair["cases"])
        check(sign(changes), pair["inference"]["sign_p"])
        check(sum(changes) / len(entries), pair["wrong_approval_reduction"])
        check(
            rates["disagreement", "kept"] - rates["longest", "kept"],
            pair["retained_pass_change"],
        )
        for m, row in result["methods"].items():
            for key in ("wrong", "kept"):
                check(counts[m, key], row[key])
                check(rates[m, key], row[key + "_rate"])
    print(
        "Independent enumeration matched all six analyses, sign tests, ties and paired decisions."
    )


if __name__ == "__main__":
    import sys

    recount(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "records")
