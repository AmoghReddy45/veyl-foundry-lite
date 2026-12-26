"""Exact minimum test cover and transfer across repositories and fault classes."""

import argparse
from collections import Counter
from fractions import Fraction
from math import comb

from parents import PINS, ROOT, digest, read, require, store
from mutation import FAULTS, locked, validate
from episodes import panel

CASES = panel()["reserved"]


def minimum(patterns, size):
    """Smallest set covering every nonempty row. Tie-break by original case order."""
    unique = sorted(set(tuple(row) for row in patterns if row))
    # Collapse tests detecting the same patterns to their earliest example.
    first = {}
    for i in range(size):
        mask = sum(1 << j for j, row in enumerate(unique) if i in row)
        if mask:
            first.setdefault(mask, i)
    best = {0: ()}
    for mask, i in first.items():
        for old, suite in list(best.items()):
            key = old | mask
            option = suite + (i,)
            if key not in best or (len(option), option) < (len(best[key]), best[key]):
                best[key] = option
    return list(best[(1 << len(unique)) - 1])


def expected_uniform(rows, size, count):
    # Each row gets the exact probability that at least one mismatch is selected.
    return sum(
        1 - Fraction(comb(size - len(r), count), comb(size, count)) for r in rows
    )


def optimal_distribution(train, test, size, count):
    # Count all tied subsets, including distinct cases with identical columns.
    # The held-out masks are only tallied after requiring full training coverage.
    masks = [sum(1 << i for i in r) for r in train if r]
    eval_masks = Counter(sum(1 << i for i in r) for r in test)
    patterns = sorted(set(masks) | set(eval_masks))
    required = sum(1 << k for k, r in enumerate(patterns) if r in masks)
    counts = [Counter() for _ in range(count + 1)]
    counts[0][0] = 1
    for i in range(size):
        col = sum(1 << k for k, r in enumerate(patterns) if r & (1 << i))
        for j in range(count, 0, -1):
            for old, amount in counts[j - 1].items():
                counts[j][col | old] += amount
    require(sum(counts[-1].values()) == comb(size, count), "subset accounting")
    require(
        not any(key & required == required for subset in counts[:-1] for key in subset),
        "nonminimal suite",
    )
    distribution = Counter()
    for key, amount in counts[-1].items():
        if key & required == required:
            score = sum(eval_masks[r] for k, r in enumerate(patterns) if key & (1 << k))
            distribution[score] += amount
    return dict(distribution)


def fold(train, test):
    suite = minimum(train, len(CASES))
    ties = optimal_distribution(train, test, len(CASES), len(suite))
    longest = sorted(range(len(CASES)), key=lambda i: -len(CASES[i][0]))[: len(suite)]
    return {
        "longest": sum(bool(set(longest).intersection(v)) for v in test),
        "optima": sum(ties.values()),
        "min": min(ties),
        "max": max(ties),
        "mean": round(sum(k * v for k, v in ties.items()) / sum(ties.values()), 6),
        "suite": [i + 1 for i in suite],
        "total": len(test),
        "caught": sum(bool(set(suite).intersection(v)) for v in test),
        "expected_uniform": round(
            float(expected_uniform(test, len(CASES), len(suite))), 6
        ),
        "first": sum(bool(set(range(len(suite))).intersection(v)) for v in test),
    }


def derive():
    data = read(ROOT / "calibration.json")
    _, _, unique = locked(ROOT / "records")
    validate(data, unique)
    matrix = {}
    by_fault = {}
    for f in FAULTS:
        hits = Counter()
        for k, row in data.items():
            measures = row[f]
            for m in ("fresh", "retained", "identity", "client", "reserved"):
                hits[m] += int(bool(measures[m]["misses"]))
            matrix[(unique[k]["job"], k, f)] = measures["reserved"]["misses"]
        by_fault[f] = dict(hits)
    rows = list(matrix.values())

    def grouped(keys, col):
        return {
            label: fold(
                [r for k, r in matrix.items() if k[col] != label],
                [r for k, r in matrix.items() if k[col] == label],
            )
            for label in keys
        }

    return {
        "matrix": digest(data),
        "faults": by_fault,
        "unique_patterns": len(set(tuple(r) for r in rows)),
        "in_sample": fold(rows, rows),
        "hold_out_project": grouped(PINS, 0),
        "hold_out_fault": grouped(FAULTS, 2),
    }


def verify():
    facts = derive()
    require(digest(facts) == digest(read(ROOT / "transfer.json")), "transfer drift")
    return facts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", action="store_true")
    if p.parse_args().record:
        store(ROOT / "transfer.json", derive())
    summary = verify()
    print(summary["in_sample"], summary["unique_patterns"], "distinct rows.")
    for key in ("hold_out_project", "hold_out_fault"):
        rows = list(summary[key].values())
        print(
            key,
            {
                n: round(sum(row[n] for row in rows), 4)
                for n in (
                    "caught",
                    "total",
                    "expected_uniform",
                    "first",
                    "longest",
                    "mean",
                    "min",
                    "max",
                )
            },
        )
