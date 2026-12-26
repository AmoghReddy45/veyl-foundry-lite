"""Check an equal three-case budget by exhaustive enumeration of column types."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations_with_replacement
from math import comb, prod

from episodes import panel
from parents import ROOT, read, require, store, digest
from transfer import verify


def enumerate_columns(rows, size, budget):
    # Group identical tested outcomes, keeping exact multiplicities of distinct cases.
    columns = Counter(
        frozenset(j for j, indices in enumerate(rows) if i in indices)
        for i in range(size)
    )
    subsets = Counter()
    for group in combinations_with_replacement(columns, budget):
        ways = prod(comb(columns[t], m) for t, m in Counter(group).items())
        if ways:
            subsets[frozenset().union(*group)] += ways
    require(sum(subsets.values()) == comb(size, budget), "subset multiplicity")
    return subsets


def score(subsets, train, test):
    hist = Counter()
    for observed, ways in subsets.items():
        if train <= observed:
            hist[sum(test[i] for i in observed)] += ways
    return {
        "minimum": min(hist),
        "maximum": max(hist),
        "mean": round(sum(i * n for i, n in hist.items()) / sum(hist.values()), 6),
        "subsets": sum(hist.values()),
    }


def diverse(cases):
    # No observations or failure labels. Cover adjacent operations, then prefer
    # shorter scripts and earlier positions. A trace starts and ends explicitly.
    features = []
    for script, _, _ in cases:
        features.append(set(zip("^" + script, script + "$")))
    remaining = set(range(len(cases)))
    used = set()
    picks = []
    for _ in range(3):
        i = min(
            remaining, key=lambda j: (-len(features[j] - used), len(cases[j][0]), j)
        )
        picks.append(i)
        remaining.remove(i)
        used.update(features[i])
    return picks


def derive():
    summary = verify()
    cases = panel()["reserved"]
    raw = read(ROOT / "calibration.json")
    by_key = {
        v["patch"]: v["name"]
        for v in read(ROOT / "records/selection.json")["gates"].values()
    }
    patterns = defaultdict(list)
    for k, v in raw.items():
        for f, info in v.items():
            patterns[tuple(info["reserved"]["misses"])].append((by_key[k], f))
    rows = list(patterns)
    distinct = []
    seen = set()
    for i in sorted(range(len(cases)), key=lambda j: -len(cases[j][0])):
        if cases[i][0] not in seen:
            seen.add(cases[i][0])
            distinct.append(i)
        if len(distinct) == 3:
            break
    selections = {"longest_distinct": distinct, "bigrams": diverse(cases)}
    all_subsets = {k: enumerate_columns(rows, len(cases), k) for k in range(4)}
    result = {"cases": {k: [i + 1 for i in picks] for k, picks in selections.items()}}
    for column, key in enumerate(["hold_out_project", "hold_out_fault"]):
        result[key] = {}
        for label, fold in summary[key].items():
            train = set()
            test = Counter()
            for j, group in enumerate(patterns.values()):
                for item in group:
                    if item[column] == label:
                        test[j] += 1
                    else:
                        train.add(j)
            require(sum(test.values()) == fold["total"], "test roster")
            size = len(fold["suite"])
            require(not any(train <= r for r in all_subsets[size - 1]), "non-minimal")
            check = score(all_subsets[size], train, test)
            require(
                [check[k] for k in ("minimum", "maximum", "mean", "subsets")]
                == [fold[k] for k in ("min", "max", "mean", "optima")],
                "ties",
            )
            estimates = score(all_subsets[3], train, test)
            scores = {
                s: sum(
                    test[j] for j, r in enumerate(rows) if set(r).intersection(picks)
                )
                for s, picks in selections.items()
            }
            result[key][label] = {
                **estimates,
                **scores,
                "uniform": score(all_subsets[3], set(), test)["mean"],
            }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", action="store_true")
    path = ROOT / "fixed.json"
    computed = derive()
    if p.parse_args().record:
        store(path, computed)
    require(digest(read(path)) == digest(computed), "budget drift")
    print(computed["cases"])
    for key in ("hold_out_project", "hold_out_fault"):
        print(
            key,
            {
                k: round(sum(r[k] for r in computed[key].values()), 5)
                for k in (
                    "mean",
                    "uniform",
                    "longest_distinct",
                    "bigrams",
                    "minimum",
                    "maximum",
                )
            },
        )
