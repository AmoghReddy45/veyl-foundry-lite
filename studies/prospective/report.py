"""Portable measurement reconstruction. No submission or reference is executed."""

import argparse
import csv
import io
from collections import Counter
from pathlib import Path

from challenge import verify as verify_challenges
from decisions import summarize
from design import SPECS, indices
from lab import ROOT, digest, read, require, store
from measure import draw, evidence

MODES = ("primary", "sample_only", "census", "unique", "informative")


def derive(folder):
    entries, selection, suites = evidence(folder)
    extra = verify_challenges(folder)
    controls = read(ROOT / "controls.json")
    samples = draw()
    analyses = {mode: summarize(selection, suites, controls, mode) for mode in MODES}
    rows = []
    for k, t in entries.items():
        g = selection["gates"][k]
        name = g["task"]
        sha = g["patch"]
        ev = suites.get(sha)

        wrong_questions = []
        if sha:
            wrong_questions = [
                i + 1
                for i, (position, observed) in enumerate(
                    zip(indices(name), selection["observations"][sha], strict=True)
                )
                if digest(observed) != digest(controls[name]["outputs"][position])
            ]

        def status(field, ev=ev):
            if ev is None:
                return "not graded"
            return "fail" if ev[field] else "pass"

        rows.append(
            {
                "session": k,
                "repo": SPECS[name].repo,
                "workflow": name,
                "status": t["status"],
                "seconds": t["seconds"],
                "changed_files": len(t["changes"]),
                "disallowed": t["disallowed_changes"],
                "commands": t["tools"].get("command_execution", 0),
                "input_tokens": t["usage"].get("input_tokens", ""),
                "cached_input_tokens": t["usage"].get("cached_input_tokens", ""),
                "output_tokens": t["usage"].get("output_tokens", ""),
                "visible": g["status"],
                "patch": sha or "",
                "failing_questions": " ".join("Q" + str(i) for i in wrong_questions),
                "sample": status("sample_misses"),
                "census": status("all_misses"),
                "upstream": status("failed"),
                "reserved": "not graded"
                if not ev
                else "fail"
                if ev["sample_misses"] or ev["failed"]
                else "pass",
                "additional": "not graded"
                if k not in extra
                else "pass"
                if extra[k]
                else "fail",
                "sample_misses": len(ev["sample_misses"]) if ev else "",
                "other_misses": len(ev["all_misses"]) - len(ev["sample_misses"])
                if ev
                else "",
                "regressions": len(ev["failed"]) if ev else "",
            }
        )

    def totals(items):
        valid = [r for r in items if r["patch"]]
        return {
            "scheduled": len(items),
            "qualified": len(valid),
            "distinct": len({r["patch"] for r in valid}),
            "multifile": sum(r["changed_files"] > 1 for r in valid),
            "public": dict(Counter(r["visible"] for r in items)),
            "reserved": sum(r["reserved"] == "pass" for r in valid),
            "regressions": sum(r["upstream"] == "fail" for r in valid),
            "sample": sum(r["sample"] == "pass" for r in valid),
            "census": sum(r["census"] == r["upstream"] == "pass" for r in valid),
            "additional": sum(r["additional"] == "pass" for r in valid),
            "sample_only_misses": sum(
                r["reserved"] == "pass" and r["census"] == "fail" for r in valid
            ),
            "additional_misses": sum(
                r["reserved"] == "pass" and r["additional"] == "fail" for r in valid
            ),
            "questions_passed": sum(not r["failing_questions"] for r in valid),
            "all_clear": sum(
                r["upstream"] == r["census"] == r["additional"] == "pass"
                and not r["failing_questions"]
                for r in valid
            ),
            "grid_with_additional": sum(
                r["upstream"] == r["census"] == r["additional"] == "pass" for r in valid
            ),
            "output_tokens": sum(r["output_tokens"] or 0 for r in items),
        }

    by_task = {}
    for n, spec in SPECS.items():
        pool = indices(n)
        witnesses = set(controls[n]["witnesses"])
        by_task[n] = {
            **totals([r for r in rows if r["workflow"] == n]),
            "repo": spec.repo,
            "title": spec.__doc__,
            "grid": len(controls[n]["outputs"]),
            "pool": pool,
            "sample_ids": samples[n],
            "mutant_seen": bool(witnesses & set(samples[n])),
            "mutant_seen_in_pool": bool(witnesses & set(pool)),
        }
    parents = read(ROOT / "parents.json")
    distinct = {r["patch"]: r["repo"] for r in rows if r["patch"]}
    summary = {
        "totals": totals(rows),
        "sessions": dict(Counter(r["status"] for r in rows)),
        "total_cli_seconds": round(sum(r["seconds"] for r in rows), 3),
        "commands": sum(r["commands"] for r in rows),
        "reported_usage": dict(
            sum((Counter(t["usage"]) for t in entries.values()), Counter())
        ),
        "missing_usage": [k for k, v in entries.items() if not v["usage"]],
        "mutation_hits": sum(t["mutant_seen"] for t in by_task.values()),
        "qualifying_workflows": sum(t["qualified"] > 0 for t in by_task.values()),
        "all_reserved_cases": sum(t["grid"] - 7 for t in by_task.values()),
        "executed_reserved_cases": sum(
            len(read(folder / "audit" / (sha + ".json"))["outcomes"])
            for sha in distinct
        ),
        "executed_regressions": sum(
            list(parents[n]["tests"].values()).count("passed")
            for n in distinct.values()
        ),
        "workflows": by_task,
        "comparisons": analyses,
    }
    require(
        summary["totals"]["reserved"] == analyses["primary"]["passed"], "counts differ"
    )
    require(
        summary["totals"]["census"] == analyses["census"]["passed"], "census differs"
    )
    table = io.StringIO()
    w = csv.DictWriter(table, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return summary, table.getvalue()


def manifest(folder):
    return {
        str(p.relative_to(folder)): digest(p.read_bytes())
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p != folder / "manifest.json" and p.name != ".DS_Store"
    }


def lock_report(folder):
    result, table = derive(folder)
    store(folder / "results.json", result)
    with (folder / "attempts.csv").open("x") as f:
        f.write(table)
    store(folder / "manifest.json", manifest(folder))


def verify(folder):
    supp = read(ROOT / "supplement.json")
    for f, v in supp["files"].items():
        require(digest((ROOT / f).read_bytes()) == v, "secondary design drift")
    require(manifest(folder) == read(folder / "manifest.json"), "file drift")
    result, table = derive(folder)
    require(digest(result) == digest(read(folder / "results.json")), "report drift")
    require(table == (folder / "attempts.csv").read_text(), "table drift")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, nargs="?", default=ROOT / "records")
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    if args.record:
        lock_report(args.folder)
    result = verify(args.folder)
    print(result["totals"])
    print(result["comparisons"]["primary"]["paired"])
