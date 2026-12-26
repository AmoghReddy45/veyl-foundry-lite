"""Prespecified estimands, answer budgets and repository-level comparison."""

import json
from collections import defaultdict
from fractions import Fraction
from statistics import mean

from design import SPECS, domain, indices
from lab import digest
from policies import METHODS, approval, choose, paired


def plan(name, observations):
    cases = domain(SPECS[name])
    questions = [
        json.dumps(cases[i], ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        for i in indices(name)
    ]
    return choose({"probes": questions, "boundary": 0}, observations)


def convert(value):
    if isinstance(value, dict):
        return {k: convert(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [convert(v) for v in value]
    if isinstance(value, (float, Fraction)):
        return round(float(value), 9)
    return value


def summarize(selection, suites, controls, mode="primary"):
    tasks = {}
    active = defaultdict(list)
    for name, spec in SPECS.items():
        ids = {
            k: v["patch"]
            for k, v in selection["gates"].items()
            if v["task"] == name and v["qualified"]
        }
        if mode == "unique":
            ids = {
                next(k for k, v in ids.items() if v == sha): sha
                for sha in sorted(set(ids.values()))
            }
        if not ids:
            continue
        outputs = selection["observations"]
        rule = plan(name, [outputs[v] for v in ids.values()])
        if mode == "informative" and not max(rule["pairs"]):
            continue
        key = [controls[name]["outputs"][i] for i in indices(name)]
        cases = {}
        for k, v in ids.items():
            ev = suites[v]
            tests = not ev["failed"]
            sampled = not ev["sample_misses"]
            exhaustive = not ev["all_misses"]
            passed = (
                exhaustive and tests
                if mode == "census"
                else sampled
                if mode == "sample_only"
                else sampled and tests
            )
            cases[k] = {"passed": passed, "approval": approval(outputs[v], key, rule)}
        metrics = {}
        for m in METHODS:
            metrics[m] = {
                label: sum(
                    (c["approval"][m] for c in cases.values() if c["passed"] == truth),
                    Fraction(),
                )
                for label, truth in (("wrong", False), ("retained", True))
            }
        active[spec.repo].append(name)
        tasks[name] = {
            "eligible": len(ids),
            "passed": sum(x["passed"] for x in cases.values()),
            "metrics": metrics,
            "pairs": rule["pairs"],
        }
    n = sum(t["eligible"] for t in tasks.values())
    good = sum(t["passed"] for t in tasks.values())
    strategies = {}
    for m in METHODS:
        out = {}
        for what in ("wrong", "retained"):
            out[what] = sum((t["metrics"][m][what] for t in tasks.values()), Fraction())
            out[what + "_by_repo"] = {
                repo: mean(
                    [tasks[t]["metrics"][m][what] / tasks[t]["eligible"] for t in names]
                )
                for repo, names in active.items()
            }
            out["macro_" + what] = (
                mean(out[what + "_by_repo"].values()) if active else None
            )
        out.update(
            answers=len(tasks) * (0 if m == "visible" else 6 if m == "all_six" else 1),
            executions=n
            * (
                0
                if m == "visible"
                else 6
                if m in ("disputed", "disagreement", "all_six")
                else 1
            ),
            false_approval=out["wrong"] / (n - good) if n > good else None,
            false_rejection=1 - out["retained"] / good if good else None,
        )
        strategies[m] = out
    fixed = strategies["boundary"]
    adaptive = strategies["disagreement"]
    differences = {
        repo: fixed["wrong_by_repo"][repo] - adaptive["wrong_by_repo"][repo]
        for repo in sorted(active)
    }
    test = paired(list(differences.values()))
    switch = bool(
        mode == "primary"
        and len(active) >= 8
        and test["delta"] > 0
        and test["p"] < 0.05
        and adaptive["macro_retained"] >= fixed["macro_retained"]
    )
    return convert(
        {
            "n": n,
            "passed": good,
            "repos": len(active),
            "workflows": len(tasks),
            "strategies": strategies,
            "tasks": tasks,
            "repository_deltas": differences,
            "paired": test,
            "switch": switch,
        }
    )
