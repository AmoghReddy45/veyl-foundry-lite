"""Independent enumeration of the headline results from saved diffs and observations.
This path imports no other study module, never executes a patch and has no ML dependency.
"""

import hashlib
import itertools
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def sha(obj):
    return hashlib.sha256(
        json.dumps(
            obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def check(value, expected):
    if value == expected:
        return
    if (
        isinstance(expected, (int, float))
        and isinstance(value, (int, float))
        and abs(value - expected) < 1e-8
    ):
        return
    raise ValueError(f"observed {value}, expected {expected}")


def verify(folder):
    result = read(folder / "results.json")
    pins = read(ROOT / "pins.json")
    controls = read(ROOT / "controls.json")
    allocation = read(folder / "selection.json")
    measured = read(folder / "audit.json")["suites"]
    rosters = read(ROOT / "tests.json")
    check(set(controls), set(rosters))
    for name, r in rosters.items():
        for ref in ["target", "parent"]:
            base = controls[name][ref]["suite"]
            check(len(r), base["size"])
            check(sha(r), base["roster"])
            check(set(base["skipped"] + base["failed"]) <= set(r), True)
        check(len(pins[name]["files"]) >= 2, True)
    groups = {
        k: {arm: [] for arm in ["short", "extended", "continued"]} for k in controls
    }
    for file in (folder / "evaluation").glob("*.json"):
        data = read(file)
        more = read(folder / "continuation" / file.name)["added"]
        n = data["job"]
        for arm in groups[n]:
            t = (
                more[-1]
                if arm == "continued" and more
                else data["arms"]["extended" if arm == "continued" else arm][-1]
            )
            end = t["outcome"]
            if end["status"] == "pass":
                check(
                    sha(end["detail"]),
                    sha({"result": controls[n]["target"]["visible"]["result"]}),
                )
                key = sha([n, end["diff"]])
                run = measured[key]
                check(set(run["failed"]) <= set(rosters[n]), True)
                check(run["skipped"], controls[n]["target"]["suite"]["skipped"])
                check(run["roster"], sha(rosters[n]))
            else:
                key = None
            groups[n][arm].append(key)
    for arm in ["short", "extended", "continued"]:
        keys = [k for n in groups for k in groups[n][arm]]
        check(len(keys), 48)
        check(result["counts"][arm]["qualified"], sum(x is not None for x in keys))
        check(
            result["counts"][arm]["audited_pass"],
            sum(x is not None and not measured[x]["failed"] for x in keys),
        )
        verify_choices(
            result["policies"]["primary" if arm == "extended" else arm],
            {n: g[arm] for n, g in groups.items()},
            8,
            allocation["outputs"],
            allocation["plans"][arm],
            measured,
        )
    print("Recomputed three local arms and seven rules by enumeration.")


def verify_choices(summary, groups, size, pool, plans, measured):
    controls = read(ROOT / "controls.json")
    jobs = read(ROOT / "questions.json")
    outcomes = Counter()
    deltas = []
    for name, arms in groups.items():
        check(len(arms), size)
        keys = list(filter(None, arms))
        if not keys:
            continue
        q = range(6)

        def outputs(i, k):
            cell = pool[k][i]
            return sha(cell) if "result" in cell else None

        pairs = [
            sum(
                outputs(i, x) != outputs(i, y)
                for x, y in itertools.combinations(keys, 2)
            )
            for i in q
        ]
        check(pairs, plans[name]["pairs"])
        methods = {
            "visible": [[]],
            "random": [[i] for i in q],
            "boundary": [[jobs[name]["boundary"]]],
            "longest": [[max(q, key=lambda i: len(jobs[name]["probes"][i].encode()))]],
            "disputed": [[i] for i in q if pairs[i] or not sum(pairs)],
            "disagreement": [[i] for i in q if pairs[i] == max(pairs)],
            "all_six": [list(q)],
        }
        wrong = {}
        for m, variants in methods.items():

            def approval(k, variants=variants, name=name):
                return mean(
                    all(
                        outputs(i, k) == sha(controls[name]["target"]["probes"][i])
                        for i in option
                    )
                    for option in variants
                )

            wrong[m] = sum(approval(k) for k in keys if measured[k]["failed"])
            right = sum(approval(k) for k in keys if not measured[k]["failed"])
            task = summary["tasks"][name]["strategies"][m]
            check(task["wrong"], wrong[m])
            check(task["retained"], right)
            outcomes[m] += wrong[m]
        deltas.append((wrong["boundary"] - wrong["disagreement"]) / len(keys))
    for m, v in outcomes.items():
        check(summary["strategies"][m]["wrong"], v)
    check(summary["paired"]["delta"], mean(deltas) if deltas else None)


def verify_agents(folder):
    controls = read(ROOT / "controls.json")
    tests = read(ROOT / "tests.json")
    result = read(folder / "results.json")
    allocation = read(folder / "selection.json")
    measured = read(folder / "audit.json")["suites"]
    groups = {n: [] for n in controls}
    for f in sorted((folder / "attempts").glob("*.json")):
        data = read(f)
        n = data["job"]
        ok = (
            data["diff"]
            and not data["disallowed_changes"]
            and sha(allocation["visible"][f.stem])
            == sha(controls[n]["target"]["visible"])
        )
        key = None
        if ok:
            key = sha([n, data["diff"]])
            audit = measured[key]
            check(audit["roster"], sha(tests[n]))
            check(audit["skipped"], controls[n]["target"]["suite"]["skipped"])
            check(set(audit["failed"]) <= set(tests[n]), True)
        groups[n].append(key)
    keys = [v for group in groups.values() for v in group if v]
    check(len(keys), result["public"].get("pass", 0))
    check(sum(not measured[v]["failed"] for v in keys), result["audits"].get("pass", 0))
    verify_choices(
        result["policies"]["primary"],
        groups,
        3,
        allocation["outputs"],
        allocation["plans"],
        measured,
    )
    print(
        "Recomputed agent eligibility, reserved passes and seven rules by enumeration."
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify(ROOT / "records")
        verify_agents(ROOT / "agents")
    elif len(sys.argv) == 3 and sys.argv[1] == "--agents":
        verify_agents(Path(sys.argv[2]))
    else:
        verify(Path(sys.argv[1]))
