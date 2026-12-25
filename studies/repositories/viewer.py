"""Build a self-contained, read-only explorer from the verified measurements."""

import argparse
import json

from analysis import verify
from evaluate import ARMS, last, load_run
from jobs import jobs
from patching import HERE, digest
from study import require


def evidence(folder):
    report = verify(folder)
    rows, selection, suites, controls = load_run(folder)
    diffs = {}
    repos = {}
    for name, job in jobs.items():
        base = controls[name]
        cases = {}
        for key, row in rows.items():
            if row["job"] != name:
                continue
            cases[key] = {}
            for arm in ARMS:
                end = last(row, arm)
                turns = row["arms"][arm]
                stream = row["streams"][turns[-1]["stream"]]
                text = (
                    stream["prefix"]
                    if turns[-1]["tokens"] < stream["generated"]
                    else stream["text"]
                )
                raw = end.get("diff", text)
                code = digest([name, raw])
                diffs[code] = raw
                cases[key][arm] = {
                    "id": code,
                    "status": end["status"],
                    "responses": [
                        [t["tokens"], t["outcome"]["status"], t["outcome"]["detail"]]
                        for t in turns
                    ],
                }
        repos[name] = {
            "repo": job["repo"],
            "title": job["request"],
            "public": job["public"],
            "expected": job["expected"],
            "parent": job["parent"],
            "target": job["target"],
            "tests": base["target"]["suite"]["size"],
            "skips": len(base["target"]["suite"]["skipped"]),
            "failures": base["parent"]["suite"]["failed"],
            "reference": base["target"]["probes"],
            "probes": job["probes"],
            "reason": job["reason"],
            "cases": cases,
        }
    methods = {}
    for arm in ARMS:
        mode = "primary" if arm == "extended" else arm
        p = report["policies"][mode]
        methods[arm] = {
            k: p[k] for k in ("strategies", "paired", "repos", "n", "passed")
        }
    return {
        "stats": report["counts"],
        "methods": methods,
        "repos": repos,
        "diffs": diffs,
        "plans": selection["plans"],
        "probes": selection["outputs"],
        "suites": suites,
    }


def render(data):
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace(
        "<", "\\u003c"
    )
    return (HERE / "viewer.template").read_text().replace("__EVIDENCE__", raw)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    target = HERE / "index.html"
    page = render(evidence(HERE / "records"))
    if not args.check:
        target.write_text(page)
    require(page == target.read_text(), "viewer drift")
    print("Checked offline explorer.")
