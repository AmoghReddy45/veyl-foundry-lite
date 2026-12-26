"""Exact expected misses for simple random testing on each reserved finite grid."""

import argparse
from fractions import Fraction
from math import comb
from pathlib import Path

from lab import ROOT, digest, read, require, store
from measure import evidence, remaining


def miss(n, failures, budget):
    if not (0 <= failures <= n and budget >= 0):
        raise ValueError("invalid draw")
    k = min(n, budget)
    return Fraction(comb(n - failures, k), comb(n, k))


def minimum(n, f):
    if not f:
        return None
    low = 0
    high = n
    while low < high:
        mid = (low + high) // 2
        if miss(n, f, mid) <= Fraction(1, 20):
            high = mid
        else:
            low = mid + 1
    return high


def curve(folder):
    _, selection, suites = evidence(folder)
    rows = {}
    for k, g in selection["gates"].items():
        if not g["qualified"]:
            continue
        n = len(remaining(g["task"]))
        ev = suites[g["patch"]]
        f = len(ev["all_misses"])
        rows[k] = {
            "population": n,
            "failures": f,
            "tests_for_95pct": minimum(n, f),
            "actual_sampling_miss": bool(f and not ev["sample_misses"]),
        }
    expected = {}
    for b in [0, 1, 3, 6, 12, 24, 48, 96]:
        cost = sum(min(x["population"], b) for x in rows.values())
        missed = sum(
            (
                miss(x["population"], x["failures"], b)
                for x in rows.values()
                if x["failures"]
            ),
            Fraction(),
        )
        expected[str(b)] = {
            "logical_executions": cost,
            "expected_misses": round(float(missed), 8),
        }
    return {"rows": rows, "curve": expected}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, nargs="?", default=ROOT / "records")
    p.add_argument("--record", action="store_true")
    opt = p.parse_args()
    result = curve(opt.folder)
    path = opt.folder / "curve.json"
    if opt.record:
        store(path, result)
    require(digest(result) == digest(read(path)), "sampling curve drift")
    print("Sampling expectations", result["curve"])
