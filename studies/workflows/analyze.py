"""Recalculate the complete paired study from raw observations, without inference."""

import argparse
from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path
from random import Random
import statistics

import reference
from design import (
    MODELS,
    RULES,
    ROOT,
    approve,
    canonical,
    fingerprint,
    load,
    primary,
    probabilities,
    save,
)
from replay import inspect, public_ok, require, survivors
from workflows import JOBS

ALL = (*RULES, "all_six")
COST = {
    "visible": 0,
    "random": 1,
    "boundary": 1,
    "longest": 1,
    "disputed": 6,
    "disagreement": 6,
    "all_six": 6,
}


def mean(values):
    return statistics.mean(values) if values else None


def ratio(n, d):
    return n / d if d else None


def paired(diffs):
    wins = sum(d > 0 for d in diffs)
    losses = sum(d < 0 for d in diffs)
    n = wins + losses
    p = (
        min(1, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)
        if n
        else 1
    )
    out = dict(
        n=len(diffs),
        wins=wins,
        losses=losses,
        ties=len(diffs) - n,
        mean=mean(diffs),
        p=p,
        bootstrap=None,
        leave_one_out=None,
    )
    if diffs:
        rng = Random(9137)
        vals = list(map(float, diffs))
        samples = sorted(
            sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(20000)
        )
        out["bootstrap"] = [samples[499], samples[19499]]
    if len(diffs) > 1:
        loo = [(sum(diffs) - v) / (len(diffs) - 1) for v in diffs]
        out["leave_one_out"] = [min(loo), max(loo)]
    return out


def gate_metrics(rates, correct):
    n = len(correct)
    good = sum(correct)
    bad = n - good
    wrong = sum((p for p, ok in zip(rates, correct, strict=True) if not ok), Fraction())
    right = sum(rates, Fraction()) - wrong
    return dict(
        accepted=wrong + right,
        wrong=wrong,
        right=right,
        approval=ratio(wrong + right, n),
        wrong_per_visible=primary(rates, correct) if n else None,
        correct_per_visible=ratio(right, n),
        false_approval_rate=ratio(wrong, bad),
        rejection_of_audit_passers=ratio(good - right, good),
    )


def compare(records, pool, audit, gold, review, mode="primary"):
    ok = survivors(records)
    tasks = {}
    for job, w in JOBS.items():
        keys = [k for k, a in ok.items() if a["job"] == job]
        if mode == "unique":
            distinct = {}
            for k in keys:
                distinct.setdefault(ok[k]["source"], k)
            keys = list(distinct.values())
        # Recompute all strategies if the candidate set changes. Neither audit
        # inputs nor labels nor model metadata are arguments to probabilities.
        methods, scores = probabilities(w, [pool[k] for k in keys])
        audit_key = [getattr(reference, job)(x) for x in w["audit"]]
        mask = [
            i
            for i, y in enumerate(audit_key)
            if mode != "agreement" or review[job][i] == y
        ]
        rows = {}
        for k in keys:
            failed = [i for i in mask if audit[k][i].get("value") != audit_key[i]]
            missed = [
                i for i, y in enumerate(gold[job][0]) if pool[k][i].get("value") != y
            ]
            gates = {
                rule: Fraction(approve(pool[k], gold[job][0], methods[rule]))
                for rule in RULES
            }
            gates["all_six"] = Fraction(int(not missed))
            rows[k] = dict(pool_misses=missed, audit_misses=failed, approvals=gates)
        judged = list(rows.values()) if mask else []
        correct = [not r["audit_misses"] for r in judged]
        scores_by_rule = {
            rule: gate_metrics([r["approvals"][rule] for r in judged], correct)
            for rule in ALL
        }
        tasks[job] = dict(
            visible=len(keys),
            audited=len(judged),
            audit_pass=sum(correct),
            audit_indices=mask,
            distinct_sources=len({ok[k]["source"] for k in keys}),
            distinct_behaviors=len({canonical(pool[k]) for k in keys}),
            pairs=scores,
            boundary=w["boundary"],
            picks={
                m: [i for i, p in enumerate(v) if p] if v else []
                for m, v in methods.items()
            },
            methods=scores_by_rule,
            decisions=rows,
        )
    used = [t for t in tasks.values() if t["audited"]]
    decisions = [r for t in used for r in t["decisions"].values()]
    correct = [not r["audit_misses"] for r in decisions]
    summary = {}
    for rule in ALL:
        rates = [r["approvals"][rule] for r in decisions]
        summary[rule] = dict(
            **gate_metrics(rates, correct),
            macro_wrong=mean([t["methods"][rule]["wrong_per_visible"] for t in used]),
            macro_right=mean([t["methods"][rule]["correct_per_visible"] for t in used]),
            extra_executions=COST[rule] * len(decisions),
            answers=len(used) * (6 if rule == "all_six" else int(rule != "visible")),
        )
    diffs = [
        t["methods"]["boundary"]["wrong_per_visible"]
        - t["methods"]["disagreement"]["wrong_per_visible"]
        for t in used
    ]
    test = paired(diffs)
    switch = bool(
        len(used) >= 6
        and test["mean"] > 0
        and test["p"] < 0.05
        and summary["disagreement"]["macro_right"] >= summary["boundary"]["macro_right"]
    )
    return dict(
        included=len(used),
        survivors=len(decisions),
        audit_pass=sum(correct),
        paired=test,
        methods=summary,
        switch=switch,
        workflows=tasks,
    )


def errors(records, pool, audit):
    public = [c for a in records.values() for t in a["turns"] for c in t["public"]]
    count = lambda cells: dict(
        Counter(c["error"].split(":")[0] for c in cells if "error" in c)
    )
    return dict(
        public=count(public),
        pool=count(c for r in pool.values() for c in r),
        audit=count(c for r in audit.values() for c in r),
    )


def numeric(obj):
    if isinstance(obj, dict):
        return {k: numeric(x) for k, x in obj.items()}
    if isinstance(obj, (tuple, list)):
        return [numeric(x) for x in obj]
    if isinstance(obj, (float, Fraction)):
        return round(float(obj), 9)
    return obj


def analyze(root):
    records, pool, audit, review = inspect(root)
    gold = reference.check()
    dissent = []
    for job, groups in gold.items():
        for i, y in enumerate(groups[1]):
            if review[job][i] != y:
                dissent.append(dict(job=job, index=i, key=y, reviewer=review[job][i]))
    out = {
        "automatic_review": {
            "cases": 48,
            "dissent": dissent,
            "unavailable": sum(d["reviewer"] is None for d in dissent),
        },
        "execution_errors": errors(records, pool, audit),
        "models": {},
    }
    for model in MODELS:
        batch = {k: a for k, a in records.items() if a["model"] == model}
        turns = [t for a in batch.values() for t in a["turns"]]
        out["models"][model] = dict(
            attempts=len(batch),
            repairs=len(turns) - len(batch),
            first_pass=sum(
                public_ok(a["turns"][0], JOBS[a["job"]]) for a in batch.values()
            ),
            public_pass=len(survivors(batch)),
            prompt_tokens=sum(t["prompt_tokens"] for t in turns),
            generated_tokens=sum(t["generated_tokens"] for t in turns),
            seconds=sum(t["seconds"] for t in turns),
        )
    for mode in ("primary", "agreement", "unique"):
        out[mode] = compare(records, pool, audit, gold, review, mode)
    return numeric(out)


def manifest(folder):
    return {
        str(p.relative_to(folder)): fingerprint(load(p))
        for p in sorted(folder.rglob("*.json"))
        if p != folder / "manifest.json"
    }


def verify(folder):
    require(
        manifest(folder) == load(folder / "manifest.json"), "record digest mismatch"
    )
    result = analyze(folder)
    require(
        canonical(result) == canonical(load(folder / "results.json")), "analysis drift"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=ROOT / "records")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.record:
        save(args.path / "results.json", analyze(args.path))
        save(args.path / "manifest.json", manifest(args.path))
    report = verify(args.path)
    for mode in ("primary", "agreement", "unique"):
        r = report[mode]
        print(
            mode,
            r["survivors"],
            "visible passers,",
            r["audit_pass"],
            "audit passers.",
            r["paired"],
        )
    print("Change the default rule:", report["primary"]["switch"])
