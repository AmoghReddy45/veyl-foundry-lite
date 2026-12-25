"""Precommitted paired endpoints. No test outputs flow into question choice."""

from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import comb
import random
import statistics
from patching import digest

METHODS = (
    "visible",
    "boundary",
    "random",
    "longest",
    "disputed",
    "disagreement",
    "all_six",
)


def choose(job, rows):
    if len(job["probes"]) != 6 or any(len(r) != 6 for r in rows):
        raise ValueError("wrong pool size")
    ix = list(range(6))
    pairs = []
    for i in ix:
        categories = Counter(
            digest(r[i]["result"]) if "result" in r[i] else "error" for r in rows
        )
        pairs.append(sum(x * y for x, y in combinations(categories.values(), 2)))
    longest = max(ix, key=lambda i: len(job["probes"][i].encode()))
    return dict(
        pairs=pairs,
        choices=dict(
            visible=[],
            boundary=[job["boundary"]],
            random=ix,
            longest=[longest],
            disputed=[i for i in ix if pairs[i]] or ix,
            disagreement=[i for i in ix if pairs[i] == max(pairs)],
            all_six=ix,
        ),
    )


def approval(observations, key, selection):
    if len(key) != 6 or len(observations) != 6:
        raise ValueError("incomplete pool")
    correct = [digest(x) == digest(y) for x, y in zip(observations, key, strict=True)]
    return {
        m: Fraction(1)
        if m == "visible"
        else Fraction(int(all(correct)))
        if m == "all_six"
        else Fraction(sum(correct[i] for i in ids), len(ids))
        for m, ids in selection["choices"].items()
    }


def paired(diffs):
    win = sum(d > 0 for d in diffs)
    loss = sum(d < 0 for d in diffs)
    n = win + loss
    out = dict(
        n=len(diffs),
        win=win,
        loss=loss,
        tie=len(diffs) - n,
        delta=None,
        interval=None,
        loo=None,
        p=min(1, 2 * sum(comb(n, i) for i in range(min(win, loss) + 1)) / 2**n),
    )
    if diffs:
        out["delta"] = statistics.mean(diffs)
        rng = random.Random(4119)
        floats = list(map(float, diffs))
        samples = sorted(
            sum(rng.choices(floats, k=len(floats))) / len(floats) for _ in range(20000)
        )
        out["interval"] = [samples[499], samples[19499]]
        if len(diffs) > 1:
            leave = [(sum(diffs) - d) / (len(diffs) - 1) for d in diffs]
            out["loo"] = [min(leave), max(leave)]
    return out
