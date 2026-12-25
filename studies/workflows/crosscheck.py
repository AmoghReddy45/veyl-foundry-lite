"""Independent brute-force reconstruction of the primary table from JSON cells.
No imports from the strategy, grading or analysis implementations.
"""

from fractions import Fraction
from itertools import combinations
from pathlib import Path
import json
import statistics
from workflows import JOBS


def read(p):
    return json.loads(p.read_text())


def equal(reported, actual):
    if actual is None or reported is None:
        if reported is not actual:
            raise ValueError("undefined rate incorrectly represented")
    elif abs(float(reported) - float(actual)) > 0.000000001:
        raise ValueError(f"reported {reported}, enumerated {actual}")


def verify_independently(root):
    report = read(root / "results.json")["primary"]
    cases = read(Path(__file__).with_name("traces.json"))
    attempts = [read(p) for p in (root / "attempts").glob("*.json")]
    probes = read(root / "selection.json")["outputs"]
    final = read(root / "audit.json")["outputs"]
    difference = []
    total = {
        r: [0, 0, 0, [], []]
        for r in (
            "visible",
            "boundary",
            "longest",
            "random",
            "disputed",
            "disagreement",
            "all_six",
        )
    }
    for name, w in JOBS.items():
        local = [a for a in attempts if a["job"] == name]
        ids = [
            a["id"]
            for a in local
            if [y.get("value") for y in a["turns"][-1]["public"]]
            == [p[1] for p in w["visible"]]
        ]
        rs = report["workflows"][name]
        equal(len(local), 6)
        equal(rs["visible"], len(ids))
        if set(ids) != set(rs["decisions"]):
            raise ValueError("unexpected membership")
        if not ids:
            continue
        qs = range(6)

        def answer(i, col):
            return probes[i][col].get("value")

        distance = [
            sum(answer(i, k) != answer(j, k) for i, j in combinations(ids, 2))
            for k in qs
        ]
        if distance != rs["pairs"]:
            raise ValueError("pair mismatch")
        # Each element is a complete deterministic choice of the questions to check.
        by_rule = {
            "visible": [[]],
            "boundary": [[w["boundary"]]],
            "longest": [[max(qs, key=lambda k: len(w["pool"][k]))]],
            "random": [[k] for k in qs],
            "disputed": [[k] for k in qs if distance[k] or not any(distance)],
            "disagreement": [[k] for k in qs if distance[k] == max(distance)],
            "all_six": [list(qs)],
        }
        passes = {
            i for i in ids if [c.get("value") for c in final[i]] == cases[name][1]
        }
        equal(rs["audit_pass"], len(passes))
        losses = {}
        for rule, options in by_rule.items():
            n = Fraction(1, len(options))
            false = true = Fraction()
            for i in ids:
                expected = n * sum(
                    all(answer(i, k) == cases[name][0][k] for k in choice)
                    for choice in options
                )
                equal(rs["decisions"][i]["approvals"][rule], expected)
                if i in passes:
                    true += expected
                else:
                    false += expected
            losses[rule] = false / len(ids)
            equal(rs["methods"][rule]["wrong"], false)
            equal(rs["methods"][rule]["right"], true)
            total[rule][0] += false
            total[rule][1] += true
            total[rule][2] += len(ids) * (
                6
                if rule in ("disputed", "disagreement", "all_six")
                else int(rule != "visible")
            )
            total[rule][3].append(losses[rule])
            total[rule][4].append(true / len(ids))
        difference.append(losses["boundary"] - losses["disagreement"])
    for rule, (false, true, runs, wrong_rates, right_rates) in total.items():
        row = report["methods"][rule]
        for key, v in [
            ("wrong", false),
            ("right", true),
            ("extra_executions", runs),
            ("macro_wrong", statistics.mean(wrong_rates) if wrong_rates else None),
            ("macro_right", statistics.mean(right_rates) if right_rates else None),
        ]:
            equal(row[key], v)
    equal(report["paired"]["mean"], statistics.mean(difference) if difference else None)
    print(
        "All seven strategies independently reproduced by enumerating question choices."
    )


if __name__ == "__main__":
    import sys

    verify_independently(
        Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("records")
    )
