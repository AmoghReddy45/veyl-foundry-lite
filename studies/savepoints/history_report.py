"""Rebuild an audit and two paired CSV exports without running any submitted code."""

import argparse
import csv
import io
from collections import Counter
from pathlib import Path

from parents import ROOT, read, digest, require, store
from evaluate_history import evidence
from decisions_history import compare, decide, METHODS
from identity_panel import verify as verify_identity
from episodes import panel, RESERVED


def csv_rows(rows, fields):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def derive(folder):
    entries, selection, audits = evidence(folder)
    controls = read(ROOT / "controls.json")
    roster = read(ROOT / "parents.json")
    reserved = panel()["reserved"]
    family = {s: group for group, items in RESERVED.items() for s in items}
    summaries = {
        mode: compare(selection, audits, mode)
        for mode in ("primary", "unique", "combined")
    }
    attempts = []
    pairs = []
    by_family = Counter()
    per_submission = {}
    usage = Counter()
    reasons = Counter()
    status = Counter()
    for k, t in entries.items():
        status[t["status"]] += 1
        usage.update(t["usage"])
        g = selection["gates"][k]
        key = g["patch"]
        reasons[g["status"]] += 1
        row = {
            "case": k,
            "repository": t["job"],
            "status": t["status"],
            "seconds": t["seconds"],
            "commands": t["tools"].get("command_execution", 0),
            "files": len(t["changes"]),
            "disallowed": t["disallowed_changes"],
            "input_tokens": t["usage"].get("input_tokens", ""),
            "cached_input_tokens": t["usage"].get("cached_input_tokens", ""),
            "output_tokens": t["usage"].get("output_tokens", ""),
            "visible": g["status"],
            "patch": key,
            "reserved": "ungraded",
            "misses": None,
            "regressions": None,
        }
        if key:
            n = t["job"]
            a = audits[key]
            row.update(
                reserved="fail" if a["misses"] else "pass",
                misses=len(a["misses"]),
                regressions=len(a["failed"]),
            )
            counts = Counter(family[reserved[i][0]] for i in a["misses"])
            by_family.update(list(counts))
            decisions = decide(
                n,
                selection["observations"][key],
                selection["plans"][n],
                not a["failed"],
                controls,
            )
            pairs.append(
                {
                    "case": k,
                    "repository": n,
                    "workflow": n + "-history",
                    "audit": row["reserved"],
                    **{m: str(decisions[m]) for m in METHODS},
                }
            )
            per_submission[k] = {
                "failed_families": dict(counts),
                "first_miss": a["misses"][0] if a["misses"] else None,
            }
        attempts.append(row)
    main = summaries["primary"]
    require(
        len(pairs) == main["n"]
        and sum(row["audit"] == "pass" for row in pairs) == main["passes"],
        "primary counts",
    )
    sample_fields = ["case", "repository", "workflow", "audit", *METHODS]
    pending = [{**r, "audit": "pending"} for r in pairs]
    eligible = [r for r in attempts if r["patch"]]
    result = {
        "sessions": dict(status),
        "gates": dict(reasons),
        "usage": dict(usage),
        "unreported": [k for k, t in entries.items() if not t["usage"]],
        "distinct": len(audits),
        "multifile": sum(r["files"] > 1 for r in eligible),
        "commands": sum(r["commands"] for r in attempts),
        "seconds": round(sum(r["seconds"] for r in attempts), 3),
        "failed_families": {n: by_family[n] for n in RESERVED},
        "graded": per_submission,
        "observations": len(audits) * len(reserved),
        "regression_executions": sum(
            list(roster[a["name"]]["tests"].values()).count("passed")
            for a in audits.values()
        ),
        "comparisons": summaries,
        "automated_label": "all reserved continuations matched",
        "human": "pending",
        "secondary_identity_mismatches": sorted(verify_identity(folder)),
    }
    files = {
        "attempts.csv": csv_rows(attempts, attempts[0].keys()),
        "paired.csv": csv_rows(pairs, sample_fields),
        "unreviewed.csv": csv_rows(pending, sample_fields),
    }
    return result, files


def manifest(folder):
    return {
        str(p.relative_to(folder)): digest(p.read_bytes())
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p != folder / "manifest.json" and p.name != ".DS_Store"
    }


def record(folder):
    result, files = derive(folder)
    store(folder / "results.json", result)
    for f, data in files.items():
        with (folder / f).open("x") as out:
            out.write(data)
    store(folder / "manifest.json", manifest(folder))


def verify(folder):
    require(
        read(folder / "manifest.json") == manifest(folder),
        "file inventory or content drift",
    )
    result, files = derive(folder)
    require(digest(read(folder / "results.json")) == digest(result), "report drift")
    for f, data in files.items():
        require((folder / f).read_text() == data, "CSV drift " + f)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, nargs="?", default=ROOT / "records")
    p.add_argument("--record", action="store_true")
    a = p.parse_args()
    if a.record:
        record(a.folder)
    out = verify(a.folder)
    print({k: v for k, v in out.items() if k not in {"comparisons", "graded"}})
    print("Primary", out["comparisons"]["primary"]["test"])
