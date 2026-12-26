"""Frozen decisions. Selection consumes unlabeled probes only."""

from collections import Counter
from math import comb
from fractions import Fraction
from parents import digest
from corpus import panel


def choices(keys, observations):
    scores = []
    for i in range(6):
        counts = Counter(digest(observations[k][i]) for k in keys)
        scores.append(comb(len(keys), 2) - sum(comb(c, 2) for c in counts.values()))
    return {
        "scores": scores,
        "ties": [i for i, s in enumerate(scores) if s == max(scores)],
    }


def coherent(args, out):
    """A label-free check for structure, bounds and plan/application agreement."""
    if not isinstance(out, list) or len(out) != 2:
        return False
    edits, expected = out
    if not isinstance(edits, list) or not isinstance(expected, str):
        return False
    source = args[0]
    prev = 0
    result = ""
    for entry in edits:
        if not isinstance(entry, list) or len(entry) != 3:
            return False
        a, b, s = entry
        if (
            type(a) != int
            or type(b) != int
            or not prev <= a <= b <= len(source)
            or not isinstance(s, str)
        ):
            return False
        result += source[prev:a] + s
        prev = b
    return result + source[prev:] == expected


def decide(n, out, plan, upstream):
    suite = panel()[n]["probe"]
    hits = [
        digest(v) == digest(case["answer"]) for case, v in zip(suite, out, strict=True)
    ]
    longest = max(range(6), key=lambda i: len(suite[i]["args"][0]))
    ties = plan["ties"]
    return {
        "visible": 1,
        "upstream": int(upstream),
        "coherence": int(
            all(coherent(c["args"], v) for c, v in zip(suite, out, strict=True))
        ),
        "simple": int(hits[0]),
        "combined": int(hits[5]),
        "longest": int(hits[longest]),
        "disagreement": Fraction(sum(hits[i] for i in ties), len(ties)),
        "all_six": int(all(hits)),
        **{
            "random_" + str(k): Fraction(comb(sum(hits), k), comb(6, k))
            for k in range(1, 7)
        },
    }


def audit_pass(n, out, upstream, mode):
    expected = panel()[n]["reserved"]

    def text_only(pair):
        return pair[1] if isinstance(pair, list) and len(pair) == 2 else None

    return all(
        digest(text_only(v)) == digest(c["answer"][1])
        if mode == "text"
        else digest(v) == digest(c["answer"])
        for i, (v, c) in enumerate(zip(out, expected, strict=True))
        if mode != "lf" or i < 13
    ) and (upstream or mode != "regression")
