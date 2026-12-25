"""Frozen decisions. All indices in machine-readable records are zero-based."""

from fractions import Fraction
from collections import Counter
from itertools import combinations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ["Qwen3.5-9B-4bit", "Qwen3.5-27B-4bit"]
REPEATS = 3
K = 6
RULES = ("visible", "random", "boundary", "longest", "disputed", "disagreement")
FILES = [
    "PROTOCOL.md",
    "design.py",
    "workflows.py",
    "reference.py",
    "traces.json",
    "execute.py",
    "collect.py",
]


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def read(path):
    return Path(path).read_text()


def load(path):
    return json.loads(read(path))


def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        f.write(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n")


def freeze():
    return {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in FILES}


def check_freeze():
    if load(ROOT / "lock.json") != freeze():
        raise ValueError("study protocol drift")


def plan(jobs):
    for m, model in enumerate(MODELS):
        for i, name in enumerate(jobs):
            for rep in range(REPEATS):
                seed = 24010 + 1000 * m + 10 * i + rep
                yield (
                    name,
                    model,
                    seed,
                    fingerprint(["workflows-v1", name, seed, model])[:16],
                )


def probabilities(workflow, outputs):
    """Only publicly successful submissions' unlabeled pool outputs may enter."""
    if any(len(row) != K for row in outputs):
        raise ValueError("incomplete pool")
    scores = []
    for i in range(K):
        # A failed execution is a distinct non-answer shared by all such rows.
        counts = Counter(canonical(r[i].get("value")) for r in outputs)
        scores.append(sum(a * b for a, b in combinations(counts.values(), 2)))
    disputed = [i for i, s in enumerate(scores) if s]
    order = list(range(K))

    def uniform(ids):
        return [Fraction(int(i in ids), len(ids)) for i in order]

    longest = max(order, key=lambda i: len(workflow["pool"][i]))
    return dict(
        visible=None,
        random=uniform(order),
        boundary=uniform([workflow["boundary"]]),
        longest=uniform([longest]),
        disputed=uniform(disputed or order),
        disagreement=uniform([i for i, s in enumerate(scores) if s == max(scores)]),
    ), scores


def approve(out, gold, weights):
    if weights is None:
        return Fraction(1)
    return sum(
        w
        for value, y, w in zip(out, gold, weights, strict=True)
        if value.get("value") == y
    )


def primary(gates, audit_ok):
    # unconditional false approvals per visible passer, macro-averaged downstream
    return sum(p for p, right in zip(gates, audit_ok, strict=True) if not right) / max(
        1, len(gates)
    )
