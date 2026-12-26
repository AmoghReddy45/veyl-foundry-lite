"""Reconstruct policy approvals, costs and sensitivity analyses from fixed labels."""

from evaluate import evidence
import argparse
import csv
import io
import tempfile
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from parents import ROOT, PINS, read, require, digest, store
from secondary import validate
from rules import choices, decide, audit_pass
from corpus import panel

sys.path.append(str(ROOT.parents[1]))
from foundry_lite.paired import compare

MODES = ("primary", "unique", "lf", "text", "regression", "projection")
METHODS = (
    "visible",
    "upstream",
    "coherence",
    "simple",
    "longest",
    "disagreement",
    "random_1",
    "random_2",
    "random_3",
    "random_4",
    "random_5",
    "all_six",
)


def dump(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def cost(name):
    if name in ("visible", "upstream"):
        return 0, 0
    if name == "coherence":
        return 0, 6
    if name == "disagreement":
        return 1, 6
    if name == "all_six":
        return 6, 6
    if name.startswith("random_"):
        k = int(name[-1])
        return k, k
    return 1, 1


def table(data):
    repos = sorted(set(t["repository"] for t in data))
    counts = Counter(t["repository"] for t in data)
    weights = [Fraction(1, len(repos) * counts[t["repository"]]) for t in data]
    out = {}
    for m in METHODS:
        row = {}
        for label, key in (("fail", "wrong"), ("pass", "kept")):
            values = [
                Fraction(t[m]) if t["audit"] == label else Fraction() for t in data
            ]
            row[key] = float(sum(values))
            row[key + "_rate"] = float(
                sum(v * w for v, w in zip(values, weights, strict=True))
            )
        a, r = cost(m)
        row.update(answers=a * len(repos), runs=r * len(data))
        out[m] = row
    return out


def analyze(mode, roster, selection, details, outcomes, projections):
    gates = selection["gates"]
    obs = selection["observations"]
    keys = [t["id"] for t in roster.values() if gates[t["id"]]["patch"]]
    if mode == "unique":
        earliest = {}
        for k in keys:
            earliest.setdefault(gates[k]["patch"], k)
        keys = list(earliest.values())
    require(keys, "No qualifying attempts. Yield only.")
    plans = {
        n: choices([gates[k]["patch"] for k in keys if gates[k]["name"] == n], obs)
        for n in PINS
    }
    data = []
    for k in keys:
        g = gates[k]
        n, h = g["name"], g["patch"]
        upstream = not details[h]["failed"]
        rules = decide(n, obs[h], plans[n], upstream)
        passed = (
            all(t == "match" for t in projections[h])
            if mode == "projection"
            else audit_pass(n, outcomes[h], upstream, mode)
        )
        if mode == "primary":
            require(passed == (not details[h]["misses"]), "label drift")
        data.append(
            {
                "case": k,
                "repository": n,
                "workflow": n + "-rename",
                "audit": "pass" if passed else "fail",
                **{m: str(rules[m]) for m in METHODS},
            }
        )
    contents = dump(data)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "pairs.csv"
        path.write_text(contents)
        pair = compare(path, "longest", "disagreement")
    # Python versions differ by an ulp when summing floating-point bootstrap draws.
    if pair["inference"]["bootstrap95"]:
        pair["inference"]["bootstrap95"] = [
            round(v, 12) for v in pair["inference"]["bootstrap95"]
        ]
    methods = table(data)
    test = pair["inference"]
    switch = bool(
        pair["repositories"] >= 8
        and pair["wrong_approval_reduction"] > 0
        and test["sign_p"] is not None
        and test["sign_p"] < 0.05
        and pair["retained_pass_change"] >= 0
    )
    return {
        "pair": pair,
        "methods": methods,
        "switch_criteria_met": switch,
        "plans": plans,
    }, data


def summarize(folder):
    rows, selection, details = evidence(folder)
    projections = validate(folder)
    outcomes = {h: read(folder / "audit" / (h + ".json"))["outcomes"] for h in details}
    stats = {}
    primary = None
    for mode in MODES:
        stats[mode], data = analyze(
            mode, rows, selection, details, outcomes, projections
        )
        if mode == "primary":
            primary = data
    answers = panel()
    tests = read(ROOT / "parents.json")
    attempts = []
    total = Counter()
    disagreements = []
    for k, row in rows.items():
        gate = selection["gates"][k]
        n, h = gate["name"], gate["patch"]
        total.update(row["usage"])
        rec = {
            "case": k,
            "repository": n,
            "status": row["status"],
            "files": len(row["changes"]),
            "disallowed": row["disallowed_changes"],
            "seconds": row["seconds"],
            "commands": row["tools"].get("command_execution", 0),
            **{
                key: row["usage"].get(key, "")
                for key in ("input_tokens", "cached_input_tokens", "output_tokens")
            },
            "visible": gate["status"],
            "patch": h,
            "probe_errors": "",
            "reserved_errors": "",
            "templates_missed": "",
            "text_errors": "",
            "projection_errors": "",
            "regressions": "",
        }
        if h:
            q = selection["observations"][h]
            misses = details[h]["misses"]
            text_misses = []
            for i in misses:
                v = outcomes[h][i]
                expected = answers[n]["reserved"][i]["answer"]
                same_text = isinstance(v, list) and len(v) == 2 and v[1] == expected[1]
                if not same_text:
                    text_misses.append(i)
                disagreements.append(
                    {
                        "case": k,
                        "index": i + 1,
                        "template": (i % 13) + 1,
                        "kind": "exception"
                        if isinstance(v, dict)
                        else "plan only"
                        if same_text
                        else "text",
                        "projection": projections[h][i],
                    }
                )
            rec.update(
                probe_errors=sum(
                    digest(a) != digest(c["answer"])
                    for a, c in zip(q, answers[n]["probe"], strict=True)
                ),
                reserved_errors=len(misses),
                templates_missed=len(set(i % 13 for i in misses)),
                text_errors=len(text_misses),
                projection_errors=sum(v != "match" for v in projections[h]),
                regressions=len(details[h]["failed"]),
            )
        attempts.append(rec)
    result = {
        "analysis": stats,
        "status": dict(Counter(t["status"] for t in attempts)),
        "gates": dict(Counter(t["visible"] for t in attempts)),
        "files": dict(Counter(str(t["files"]) for t in attempts)),
        "distinct": len(details),
        "usage": dict(total),
        "seconds": round(sum(t["seconds"] for t in attempts), 3),
        "commands": sum(t["commands"] for t in attempts),
        "missing_usage": [k for k, r in rows.items() if not r["usage"]],
        "executed": sum(len(v) for v in outcomes.values()),
        "upstream_tests": sum(
            list(tests[r["name"]]["tests"].values()).count("passed")
            for r in details.values()
        ),
        "different": dict(Counter(t["kind"] for t in disagreements)),
        "default": "disagreement"
        if stats["primary"]["switch_criteria_met"]
        else "longest",
        "human": "pending",
    }
    files = {
        "paired.csv": dump(primary),
        "pending.csv": dump([{**v, "audit": "pending"} for v in primary]),
        "attempts.csv": dump(attempts),
        "mismatches.csv": dump(disagreements)
        if disagreements
        else "case,index,template,kind,projection\n",
    }
    return result, files


def manifest(folder):
    return {
        p.relative_to(folder).as_posix(): digest(p.read_bytes())
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.name != ".DS_Store" and p != folder / "manifest.json"
    }


def check(folder, record=False):
    if not record:
        require(manifest(folder) == read(folder / "manifest.json"), "manifest drift")
    summary, files = summarize(folder)
    if record:
        store(folder / "summary.json", summary)
        for name, content in files.items():
            with (folder / name).open("x") as out:
                out.write(content)
        store(folder / "manifest.json", manifest(folder))
    require(digest(summary) == digest(read(folder / "summary.json")), "summary drift")
    for name, content in files.items():
        require((folder / name).read_text() == content, "export drift " + name)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", nargs="?", type=Path, default=ROOT / "records")
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    info = check(args.folder, args.record)
    print({k: v for k, v in info.items() if k != "analysis"})
    print(info["analysis"]["primary"]["pair"])
