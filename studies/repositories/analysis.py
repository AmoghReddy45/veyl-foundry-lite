"""Portable audit: verify original observations, then rebuild every comparison."""

import argparse
import csv
import io
import statistics
from collections import Counter
from fractions import Fraction
from pathlib import Path

from evaluate import ARMS, last, load_run, qualifying
from jobs import jobs
from patching import HERE, digest, read, store
from policies import METHODS, approval, choose, paired
from study import check_lock, require


def num(x):
    if isinstance(x, dict):
        return {k: num(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [num(v) for v in x]
    if isinstance(x, (float, Fraction)):
        return round(float(x), 9)
    return x


def ratio(a, b):
    return Fraction(a, b) if b else None


def mean(vs):
    return statistics.mean(vs) if vs else None


def handle(method, values):
    n = len(values)
    good = sum(ok for prob, ok in values)
    bad = n - good
    wrong = sum((p for p, ok in values if not ok), Fraction())
    right = sum((p for p, ok in values if ok), Fraction())
    cost = (
        0
        if method == "visible"
        else 6
        if method in ("all_six", "disputed", "disagreement")
        else 1
    )
    return {
        "approved": right + wrong,
        "wrong": wrong,
        "retained": right,
        "rejected_passers": good - right,
        "wrong_per_patch": ratio(wrong, n),
        "right_per_patch": ratio(right, n),
        "false_approval_rate": ratio(wrong, bad),
        "false_rejection_rate": ratio(good - right, good),
        "executions": n * cost,
    }


def compare(rows, arm, selection, suites, controls, mode="primary"):
    eligible = qualifying(rows, arm)
    tasks = {}
    all_decisions = []
    for name, job in jobs.items():
        patches = {k: v for k, v in eligible.items() if rows[k]["job"] == name}
        if mode == "unique":
            patches = {
                next(k for k, v in patches.items() if v == sha): sha
                for sha in dict.fromkeys(patches.values())
            }
        observations = selection["outputs"]
        plan = choose(job, [observations[v] for v in patches.values()])
        if mode == "informative" and not max(plan["pairs"]):
            continue
        key = controls[name]["target"]["probes"]
        outcomes = {}
        for k, v in patches.items():
            failed = suites[v]["failed"]
            outcomes[k] = {
                "sha": v,
                "passed": not failed,
                "approvals": approval(observations[v], key, plan),
                "missed": [
                    i for i in range(6) if digest(observations[v][i]) != digest(key[i])
                ],
            }
        all_decisions.extend(outcomes.values())
        tasks[name] = {
            "count": len(outcomes),
            "passes": sum(r["passed"] for r in outcomes.values()),
            "unique": len(set(patches.values())),
            "plan": plan,
            "decisions": outcomes,
            "strategies": {
                m: handle(
                    m, [(r["approvals"][m], r["passed"]) for r in outcomes.values()]
                )
                for m in METHODS
            },
        }
    used = [t for t in tasks.values() if t["count"]]
    strategies = {}
    for method in METHODS:
        measures = handle(
            method, [(r["approvals"][method], r["passed"]) for r in all_decisions]
        )
        measures.update(
            answers=len(used)
            * (0 if method == "visible" else 6 if method == "all_six" else 1),
            macro_wrong=mean(
                [t["strategies"][method]["wrong_per_patch"] for t in used]
            ),
            macro_right=mean(
                [t["strategies"][method]["right_per_patch"] for t in used]
            ),
        )
        strategies[method] = measures
    deltas = [
        t["strategies"]["boundary"]["wrong_per_patch"]
        - t["strategies"]["disagreement"]["wrong_per_patch"]
        for t in used
    ]
    test = paired(deltas)
    switch = bool(
        len(used) >= 6
        and test["delta"] > 0
        and test["p"] < 0.05
        and strategies["disagreement"]["macro_right"]
        >= strategies["boundary"]["macro_right"]
    )
    return {
        "n": len(all_decisions),
        "passed": sum(x["passed"] for x in all_decisions),
        "repos": len(used),
        "tasks": tasks,
        "strategies": strategies,
        "paired": test,
        "switch": switch,
    }


def summarize(rows, suites, arm, limit):
    turns = [t for r in rows.values() for t in r["arms"][arm]]
    eligible = qualifying(rows, arm)
    n = len(rows)
    return {
        "attempts": n,
        "turns": len(turns),
        "tokens": sum(t["tokens"] for t in turns),
        "cap_hits": sum(t["tokens"] == limit for t in turns),
        "first_pass": sum(
            r["arms"][arm][0]["outcome"]["status"] == "pass" for r in rows.values()
        ),
        "statuses": dict(Counter(last(r, arm)["status"] for r in rows.values())),
        "qualified": len(eligible),
        "distinct": len(set(eligible.values())),
        "multifile": sum(len(last(rows[k], arm)["files"]) > 1 for k in eligible),
        "audited_pass": sum(not suites[v]["failed"] for v in eligible.values()),
        "regressed": sum(bool(suites[v]["failed"]) for v in eligible.values()),
    }


def analyze(folder):
    rows, selection, suites, controls = load_run(folder)
    limits = {
        "short": 900,
        "extended": check_lock()["cap"],
        "continued": check_lock()["cap"],
    }
    ids = {arm: qualifying(rows, arm) for arm in ARMS}
    counts = {arm: summarize(rows, suites, arm, limits[arm]) for arm in ARMS}
    grouped = {}
    for n in jobs:
        group = {k: r for k, r in rows.items() if r["job"] == n}
        grouped[n] = {arm: summarize(group, suites, arm, limits[arm]) for arm in ARMS}
    paired_results = {}
    for status in ("qualified", "audited_pass"):

        def success(arm, k, status=status):
            return k in ids[arm] and (
                status == "qualified" or not suites[ids[arm][k]]["failed"]
            )

        seen = Counter(
            ("both" if success("extended", k) else "short_only")
            if success("short", k)
            else ("extended_only" if success("extended", k) else "neither")
            for k in rows
        )
        paired_results[status] = {
            "transitions": {
                k: seen[k] for k in ("both", "short_only", "extended_only", "neither")
            },
            "paired": paired(
                [
                    Fraction(
                        g["extended"][status] - g["short"][status],
                        g["short"]["attempts"],
                    )
                    for g in grouped.values()
                ]
            ),
        }
    continuation = {
        status: paired(
            [
                Fraction(
                    g["continued"][status] - g["extended"][status],
                    g["extended"]["attempts"],
                )
                for g in grouped.values()
            ]
        )
        for status in ["qualified", "audited_pass"]
    }
    streams = [e for r in rows.values() for e in r["streams"]]
    policies = {
        m: compare(rows, "extended", selection, suites, controls, m)
        for m in ("primary", "informative", "unique")
    }
    policies["short"] = compare(rows, "short", selection, suites, controls)
    policies["continued"] = compare(rows, "continued", selection, suites, controls)
    return num(
        {
            "budgets": limits,
            "counts": counts,
            "by_repo": grouped,
            "budget_comparisons": paired_results,
            "exploratory_comparisons": continuation,
            "policies": policies,
            "inference": {
                "streams": len(streams),
                "generation_seconds": sum(x["seconds"] for x in streams),
                "generated_tokens": sum(x["generated"] for x in streams),
                "input_tokens": sum(x["input"] for x in streams),
            },
            "unique_audits": len(suites),
            "actual_audit_tests": sum(
                s["size"] - len(s["skipped"]) for s in suites.values()
            ),
        }
    )


def table(folder, report):
    rows, _selection, suites, _ = load_run(folder)
    records = []
    for key, r in rows.items():
        for arm in ARMS:
            turns = r["arms"][arm]
            end = last(r, arm)
            mode = "primary" if arm == "extended" else arm
            d = report["policies"][mode]["tasks"][r["job"]]["decisions"].get(key)
            records.append(
                dict(
                    repo=r["job"],
                    seed=r["seed"],
                    arm=arm,
                    turns=len(turns),
                    tokens=sum(t["tokens"] for t in turns),
                    public=end["status"],
                    files=len(end.get("files", [])),
                    patch=d["sha"] if d else "",
                    audit=("pass" if d["passed"] else "fail") if d else "untested",
                    failed_tests=len(suites[d["sha"]]["failed"]) if d else "",
                    **{m: d["approvals"][m] if d else 0 for m in METHODS},
                )
            )
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return out.getvalue()


def manifest(folder):
    return {
        str(p.relative_to(folder)): digest(read(p))
        for p in sorted(folder.rglob("*.json"))
        if p != folder / "manifest.json"
    }


def verify(folder):
    require(manifest(folder) == read(folder / "manifest.json"), "records changed")
    report = analyze(folder)
    require(digest(report) == digest(read(folder / "results.json")), "results drift")
    require(table(folder, report) == (folder / "attempts.csv").read_text(), "CSV drift")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", nargs="?", type=Path, default=HERE / "records")
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    if args.record:
        report = analyze(args.folder)
        store(args.folder / "results.json", report)
        with (args.folder / "attempts.csv").open("x") as f:
            f.write(table(args.folder, report))
        store(args.folder / "manifest.json", manifest(args.folder))
    report = verify(args.folder)
    for arm, c in report["counts"].items():
        print(
            arm,
            c["qualified"],
            "qualified,",
            c["audited_pass"],
            "passed reserved tests out of",
            c["attempts"],
        )
    print("Paired public yield", report["budget_comparisons"]["qualified"])
    print("Policy comparison", report["policies"]["primary"]["paired"])
