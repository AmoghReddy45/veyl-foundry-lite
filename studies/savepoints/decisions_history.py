"""One observer per execution. Question selection sees no target answers."""

from fractions import Fraction
from statistics import mean
from collections import defaultdict
from itertools import combinations

from parents import digest, read, ROOT
from policies import paired

METHODS = (
    "visible",
    "regression",
    "fresh",
    "retained",
    "random_fresh",
    "random_retained",
    "disagreement_fresh",
    "disagreement_retained",
    "all_fresh",
    "all_retained",
    "all_both",
)
SIDES = ("fresh", "retained")


def choices(keys, observations):
    def category(r):
        return digest(r["value"]) if "value" in r else "error"

    result = {}
    for side in SIDES:
        rows = [observations[k][side] for k in keys]
        pairs = [
            sum(category(a[i]) != category(b[i]) for a, b in combinations(rows, 2))
            for i in range(6)
        ]
        result[side] = [i for i, v in enumerate(pairs) if v == max(pairs)]
    return result


def decide(name, obs, plan, tests, control):
    answers = {}
    for side in SIDES:
        correct = [
            int(digest(v) == digest({"value": label[side]}))
            for v, label in zip(
                obs[side], control[name]["probe"]["expected"], strict=True
            )
        ]
        answers[side] = Fraction(correct[0])
        answers["random_" + side] = Fraction(sum(correct), 6)
        votes = plan[side]
        answers["disagreement_" + side] = Fraction(
            sum(correct[i] for i in votes), len(votes)
        )
        answers["all_" + side] = Fraction(all(correct))
    answers["all_both"] = answers["all_fresh"] * answers["all_retained"]
    answers["visible"] = Fraction(1)
    answers["regression"] = Fraction(tests)
    return answers


def numbers(value):
    if isinstance(value, dict):
        return {k: numbers(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [numbers(x) for x in value]
    if isinstance(value, (Fraction, float)):
        return round(float(value), 9)
    return value


def compare(selection, outcomes, mode="primary"):
    groups = defaultdict(list)
    control = read(ROOT / "controls.json")
    for g in selection["gates"].values():
        if g["patch"]:
            groups[g["name"]].append(g["patch"])
    observed = selection["observations"]
    summary = {}
    for n in sorted(groups):
        ids = groups[n] if mode != "unique" else sorted(set(groups[n]))
        plan = choices(ids, observed)
        accepted = {}
        truth = {}
        for k in ids:
            o = outcomes[k]
            truth[k] = not o["misses"] and (mode != "combined" or not o["failed"])
            accepted[k] = decide(n, observed[k], plan, not o["failed"], control)
        summary[n] = {
            "n": len(ids),
            "passes": sum(truth[k] for k in ids),
            "methods": {
                m: {
                    label: sum(
                        (accepted[k][m] for k in ids if truth[k] == value), Fraction()
                    )
                    for label, value in [("wrong", False), ("kept", True)]
                }
                for m in METHODS
            },
        }
    n = sum(row["n"] for row in summary.values())
    passes = sum(row["passes"] for row in summary.values())
    out = {}
    for m in METHODS:
        row = {}
        for label in ("wrong", "kept"):
            row[label] = sum(
                (v["methods"][m][label] for v in summary.values()), Fraction()
            )
            row["macro_" + label] = (
                mean(v["methods"][m][label] / v["n"] for v in summary.values())
                if summary
                else None
            )
        row["runs"] = n * (
            0
            if m in ("visible", "regression")
            else 12
            if m == "all_both"
            else 6
            if m.startswith(("all_", "disagreement_"))
            else 1
        )
        row["answers"] = len(summary) * (
            0 if m in ("visible", "regression") else 6 if m.startswith("all_") else 1
        )
        row["false_approval"] = row["wrong"] / (n - passes) if n > passes else None
        row["false_rejection"] = 1 - row["kept"] / passes if passes else None
        out[m] = row
    differences = {
        name: (r["methods"]["fresh"]["wrong"] - r["methods"]["retained"]["wrong"])
        / r["n"]
        for name, r in summary.items()
    }
    test = paired(list(differences.values()))
    switch = bool(
        mode == "primary"
        and len(summary) >= 8
        and test["delta"] > 0
        and test["p"] < 0.05
        and out["retained"]["macro_kept"] >= out["fresh"]["macro_kept"]
    )
    return numbers(
        {
            "n": n,
            "passes": passes,
            "by_repository": summary,
            "methods": out,
            "deltas": differences,
            "test": test,
            "switch": switch,
        }
    )
