"""Post-hoc baseline for full-checkout sessions using only existing test modules."""

import argparse
import shutil
from pathlib import Path

from agent_audit import attempts, restore
from jobs import jobs
from patching import HERE, digest, read, store
from runtime import checkout
from study import require, roster, suite


def measure(work):
    entries = attempts(HERE / "agents")
    samples = {}
    for name, job in jobs.items():
        trees = work / "trees" / name
        reference = {f: (trees / "target" / f).read_text() for f in job["files"]}
        changes = {"parent": {}, "target": reference}
        for key, t in entries.items():
            if t["job"] == name:
                changes[key] = restore(trees / "parent", t)
        group = {}
        for label, updates in changes.items():
            with checkout(work, name, updates) as path:
                shutil.copytree(trees / "parent" / "tests", path / "tests")
                group[label] = suite(job, path, work)
            require(
                roster(group[label]) == roster(group["parent"]),
                "parent suite roster drift",
            )
        print(
            name,
            group["parent"]["size"],
            [len(x["failed"]) for x in group.values()],
            flush=True,
        )
        samples[name] = group
    return samples


def summarize(samples):
    folder = HERE / "agents"
    entries = attempts(folder)
    audits = read(folder / "audit.json")["suites"]
    eligible = read(folder / "selection.json")["visible"]
    summary = []
    require(set(samples) == set(jobs), "missing repository")
    for name, group in samples.items():
        reference = group["target"]
        require(
            set(group)
            == {
                "parent",
                "target",
                *(k for k, t in entries.items() if t["job"] == name),
            },
            "inventory drift",
        )
        for key, trial in group.items():
            require(roster(trial) == roster(reference), "mismatched test identity")
            if key in ("parent", "target"):
                continue
            t = entries[key]
            if digest(eligible[key]) != digest({"result": jobs[name]["expected"]}):
                continue
            sha = digest([name, t["diff"]])
            summary.append(
                {
                    "id": key,
                    "audit_failures": len(audits[sha]["failed"]),
                    "parent_suite_failures": len(trial["failed"]),
                    "additional_failures": sorted(
                        set(trial["failed"])
                        - set(reference["failed"])
                        - set(group["parent"]["failed"])
                    ),
                }
            )
    return sorted(summary, key=lambda r: r["id"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    opt = p.parse_args()
    path = HERE / "parent_tests.json"
    if opt.work:
        data = measure(opt.work.resolve())
        result = {"groups": data, "decisions": summarize(data)}
        if opt.record:
            store(path, result)
        require(digest(result) == digest(read(path)), "baseline replay drift")
    baseline = read(path)
    require(baseline["decisions"] == summarize(baseline["groups"]), "baseline drift")
    print("Verified prior-test comparison.")
