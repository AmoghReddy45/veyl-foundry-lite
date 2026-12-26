"""Paired comparison of two graders on the same labeled or unreviewed cases."""

from __future__ import annotations

import csv
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from math import comb
from pathlib import Path

COLUMNS = ("case", "repository", "workflow", "audit")
LABELS = {"pass", "fail", "pending"}


@dataclass(frozen=True)
class Pair:
    case: str
    repository: str
    workflow: str
    audit: str
    baseline: Fraction
    candidate: Fraction


def _probability(value: str, line: int) -> Fraction:
    if len(value) > 64 or not re.fullmatch(r"[0-9]+(?:\.[0-9]+|/[0-9]+)?", value):
        raise ValueError(f"Invalid probability on line {line}")
    try:
        result = Fraction(value)
    except ZeroDivisionError as exc:
        raise ValueError(f"Zero denominator on line {line}") from exc
    if not 0 <= result <= 1:
        raise ValueError(f"Probability outside [0, 1] on line {line}")
    return result


def load_pairs(path: str | Path, baseline: str, candidate: str) -> list[Pair]:
    """Only explicit paired cases are allowed. Never infer a zero from a blank."""
    if baseline == candidate:
        raise ValueError("Choose two distinct strategy columns")
    cases = set()
    data = []
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, strict=True)
            header = next(reader, [])
            if (
                tuple(header[:4]) != COLUMNS
                or len(set(header)) != len(header)
                or not all(s and s.strip() == s and s.isprintable() for s in header)
            ):
                raise ValueError(
                    "Expected case,repository,workflow,audit and unique strategy columns"
                )
            methods = header[4:]
            if baseline not in methods or candidate not in methods:
                raise ValueError("Unknown strategy column")
            for row in reader:
                line = reader.line_num
                if len(row) != len(header) or not all(
                    v and v.strip() == v and v.isprintable() for v in row
                ):
                    raise ValueError(f"Incomplete or malformed pair on line {line}")
                case, repository, workflow, audit, *values = row
                if case in cases:
                    raise ValueError(f"Duplicate case on line {line}")
                if audit not in LABELS:
                    raise ValueError(f"Unknown audit on line {line}")
                cases.add(case)
                probs = dict(
                    zip(methods, (_probability(v, line) for v in values), strict=True)
                )
                data.append(
                    Pair(
                        case,
                        repository,
                        workflow,
                        audit,
                        probs[baseline],
                        probs[candidate],
                    )
                )
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV ({exc})") from exc
    if not data:
        raise ValueError("At least one paired case is required")
    return data


def _inference(deltas: list[Fraction]):
    """Repository is the resampling unit. Ties are absent from the sign test."""
    wins = sum(v > 0 for v in deltas)
    losses = sum(v < 0 for v in deltas)
    n = wins + losses
    size = len(deltas)
    tail = sum(comb(n, i) for i in range(min(wins, losses) + 1))
    result = {
        "wins": wins,
        "losses": losses,
        "ties": size - n,
        "sign_p": min(1, 2 * tail / 2**n) if n else None,
        "bootstrap95": None,
        "omit_one": None,
    }
    if size >= 2:
        total = sum(deltas)
        leave = [(total - x) / (size - 1) for x in deltas]
        result["omit_one"] = [float(min(leave)), float(max(leave))]
        # A degenerate bootstrap on all ties is not evidence of equivalence.
        if n:
            rng = random.Random(4119)
            population = list(map(float, deltas))
            draws = sorted(
                sum(rng.choices(population, k=size)) / size for _ in range(20_000)
            )
            result["bootstrap95"] = [draws[499], draws[19499]]
    return result


def _sign_changes(contributions, effect):
    """Fewest unrestricted independent case relabelings to erase the direction."""
    if not effect:
        return 0
    left = abs(effect)
    for n, magnitude in enumerate(
        sorted((abs(v) for v in contributions if v * effect > 0), reverse=True), 1
    ):
        left -= magnitude
        if left <= 0:
            return n
    raise ValueError("Unreachable label sensitivity")


def compare(path: str | Path, baseline: str, candidate: str):
    rows = load_pairs(path, baseline, candidate)
    groups = defaultdict(lambda: defaultdict(list))
    counts = Counter(r.audit for r in rows)
    for r in rows:
        groups[r.repository][r.workflow].append(r)

    overall = Fraction()
    lost_or_kept = Fraction()
    low, high = Fraction(), Fraction()
    changes = []
    by_repo = {}
    for repo, tasks in sorted(groups.items()):
        wrong = Fraction()
        unresolved = 0
        # A workflow contributes equally within a repository, regardless of
        # how many submissions were received. Preserve its full denominator.
        for attempts in tasks.values():
            for row in attempts:
                gap = (row.baseline - row.candidate) / (len(attempts) * len(tasks))
                weight = gap / len(groups)
                if row.audit == "fail":
                    wrong += gap
                    changes.append(weight)
                elif row.audit == "pass":
                    lost_or_kept -= weight
                    changes.append(-weight)
                else:
                    unresolved += 1
                    low += min(0, weight)
                    high += max(0, weight)
        by_repo[repo] = None if unresolved else wrong
        overall += wrong / len(groups)
    complete = not counts["pending"]
    stats = None
    if complete:
        stats = _inference(list(by_repo.values()))
        stats["labels_to_erase_direction"] = _sign_changes(changes, overall)
    arms = {}
    for method, field in [(baseline, "baseline"), (candidate, "candidate")]:

        def approvals(label, field=field):
            return float(sum(getattr(row, field) for row in rows if row.audit == label))

        arms[method] = {
            "wrong_on_labeled": approvals("fail"),
            "kept_on_labeled": approvals("pass"),
        }
    return {
        "baseline": baseline,
        "candidate": candidate,
        "cases": len(rows),
        "repositories": len(groups),
        "workflows": sum(map(len, groups.values())),
        "labels": {label: counts[label] for label in sorted(LABELS)},
        "strategies": arms,
        "wrong_approval_reduction": float(overall) if complete else None,
        "retained_pass_change": float(lost_or_kept) if complete else None,
        "wrong_approval_bounds": [float(overall + low), float(overall + high)],
        "by_repository": {
            r: None if v is None else float(v) for r, v in by_repo.items()
        },
        "inference": stats,
    }


def show(result, as_json=False):
    if as_json:
        return json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)
    labels = result["labels"]
    lines = [
        f"{result['candidate']} compared with {result['baseline']}",
        f"{result['cases']} paired cases · {result['workflows']} workflows · {result['repositories']} repositories",
        f"{labels['pass']} passed · {labels['fail']} failed · {labels['pending']} pending",
    ]
    for method, stats in result["strategies"].items():
        lines.append(
            f"{method} accepted {stats['wrong_on_labeled']:.3g} failing and {stats['kept_on_labeled']:.3g} passing cases in expectation"
        )
    if labels["pending"]:
        lo, hi = result["wrong_approval_bounds"]
        lines.append(
            f"Possible reduction in wrong approvals across all label assignments {lo * 100:+.3f} to {hi * 100:+.3f} pp"
        )
        lines.append("Point estimate and tests withheld until every case is reviewed.")
    else:
        test = result["inference"]
        lines.append(
            f"Reduction in wrong approvals {100 * result['wrong_approval_reduction']:+.3f} pp"
        )
        lines.append(
            f"Change in retained passes {100 * result['retained_pass_change']:+.3f} pp"
        )
        lines.append(
            f"{test['wins']} repository wins · {test['losses']} losses · {test['ties']} ties"
        )
        if not labels["fail"]:
            lines.append("No failing cases. Detection cannot be ranked.")
        if not labels["pass"]:
            lines.append("No passing cases. Retention cannot be ranked.")
        if test["sign_p"] is not None:
            lines.append(f"Two-sided sign p = {test['sign_p']:.5g}")
        if test["bootstrap95"]:
            lo, hi = test["bootstrap95"]
            lines.append(
                f"Paired repository bootstrap 95% interval {100 * lo:+.3f} to {100 * hi:+.3f} pp"
            )
        if test["labels_to_erase_direction"]:
            lines.append(
                f"Minimum independent label changes to erase the direction {test['labels_to_erase_direction']}"
            )
    return "\n".join(lines)
