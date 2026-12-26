"""Exploratory exact variation across possible shared samples, without resampling."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from math import comb
from pathlib import Path

from lab import ROOT, digest, read, require, store
from measure import evidence, remaining
from policies import approval


def masks(size, misses, budget):
    """Distribution of the bit mask of submissions detected in one workflow.

    For each subset A, count samples that hit only submissions in A by
    excluding the union of the other submissions' failures. Subtract the
    counts for proper subsets to recover the mass for exactly A.
    """
    total = comb(size, budget)
    counts = {}
    for a in range(1 << len(misses)):
        excluded = set()
        for i, failures in enumerate(misses):
            if not a & (1 << i):
                excluded.update(failures)
        allowed = comb(size - len(excluded), budget)
        counts[a] = allowed - sum(v for b, v in counts.items() if b & a == b)
    require(sum(counts.values()) == total and min(counts.values()) >= 0, "bad mass")
    return {k: Fraction(v, total) for k, v in counts.items() if v}


def convolve(a, b):
    out = Counter()
    for x, p in a.items():
        for y, q in b.items():
            out[x + y] += p * q
    return out


def sensitivity(folder):
    _, selected, evidence_by_id = evidence(folder)
    controls = read(ROOT / "controls.json")
    tasks = defaultdict(list)
    for g in selected["gates"].values():
        if g["qualified"]:
            tasks[g["task"]].append(g["patch"])
    from design import SPECS

    counts = Counter(SPECS[n].repo for n in tasks)
    effects = {Fraction(): Fraction(1)}
    escapes = {0: Fraction(1)}
    for name, ids in tasks.items():
        truth = [controls[name]["outputs"][i] for i in controls[name]["pool"]]
        rule = selected["plans"][name]
        factor = len(counts) * counts[SPECS[name].repo] * len(ids)
        cases = [evidence_by_id[key] for key in ids]
        differences = []
        for key in ids:
            probs = approval(selected["observations"][key], truth, rule)
            differences.append((probs["boundary"] - probs["disagreement"]) / factor)
        groups = masks(len(remaining(name)), [r["all_misses"] for r in cases], 24)
        local = Counter()
        missed = Counter()
        for bits, mass in groups.items():
            effect = Fraction()
            n = 0
            for i, item in enumerate(cases):
                if item["failed"] or bits & (1 << i):
                    effect += differences[i]
                elif item["all_misses"]:
                    n += 1
            local[effect] += mass
            missed[n] += mass
        effects = convolve(effects, local)
        escapes = convolve(escapes, missed)
    require(sum(effects.values()) == sum(escapes.values()) == 1, "lost mass")

    def probability(value):
        return round(float(value), 12)

    return {
        "assumption": "Separate uniform 24-case samples per workflow, shared by all submissions in that workflow.",
        "expected_delta": probability(sum(d * p for d, p in effects.items())),
        "positive": probability(sum(p for d, p in effects.items() if d > 0)),
        "negative": probability(sum(p for d, p in effects.items() if d < 0)),
        "tie": probability(effects.get(0, 0)),
        "delta_distribution": {
            str(d): probability(p) for d, p in sorted(effects.items())
        },
        "expected_escapes": probability(sum(n * p for n, p in escapes.items())),
        "escape_distribution": {
            str(n): probability(p) for n, p in sorted(escapes.items())
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT / "records")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    path = args.folder / "sensitivity.json"
    result = sensitivity(args.folder)
    if args.record:
        store(path, result)
    require(digest(result) == digest(read(path)), "sample sensitivity drift")
    print({k: v for k, v in result.items() if not k.endswith("distribution")})
