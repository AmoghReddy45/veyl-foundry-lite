"""Positive controls through the model's restricted edit interface, without a model."""

import argparse
from difflib import SequenceMatcher
from pathlib import Path

from jobs import jobs
from patching import HERE, amend, digest, read, store
from runtime import checkout, git, public, run
from study import check_lock, require, suite


def project(trees, job):
    # Keep target hunks whose original lines fit a supplied window. Anchor
    # insertions to the original line on their right or left. Leave all
    # other parent lines alone, including documentation and example code.
    text, omitted = [], {}
    for i, (file, windows) in enumerate(zip(job["files"], job["windows"], strict=True)):
        old, new = [
            (trees / stage / file).read_text().splitlines()
            for stage in ("parent", "target")
        ]
        changes = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
        for kind, a, b, c, d in changes:
            if kind == "equal":
                continue
            prefix = suffix = []
            if a == b:
                if a < len(old) and any(lo <= a + 1 <= hi for lo, hi in windows):
                    b += 1
                    suffix = old[a:b]
                elif a and any(lo <= a <= hi for lo, hi in windows):
                    a -= 1
                    prefix = old[a:b]
            if not any(lo <= a + 1 <= b <= hi for lo, hi in windows):
                omitted.setdefault(file, []).append([a, b, c, d])
                continue
            text.append(f"@@ {chr(65 + i)} {a + 1} {b}")
            text.extend(prefix + new[c:d] + suffix)
    text.append("@@ END")
    return "\n".join(text), omitted


def measure(work):
    check_lock()
    refs = read(HERE / "controls.json")
    out = {}
    for name, job in jobs.items():
        trees = work / "trees" / name
        changed_paths = (
            git(
                work / "repos" / name,
                "diff",
                "--name-only",
                job["parent"],
                job["target"],
            )
            .decode()
            .splitlines()
        )
        tests = sorted(
            f for f in changed_paths if f.startswith("tests/") and f.endswith(".py")
        )
        require(tests == sorted(job["tests"]), "changed tests " + name)
        patch, omitted = project(trees, job)
        edits, diff = amend(trees / "parent", job, patch)
        require(set(edits) == set(job["files"]), "target files " + name)
        require(public(work, name, job, patch)["status"] == "pass", "visible " + name)
        ref = refs[name]["target"]
        with checkout(work, name, edits) as path:
            probes = [
                run(job, path, work / "venv/bin/python", probe=p) for p in job["probes"]
            ]
            require(digest(probes) == digest(ref["probes"]), "probes " + name)
        with checkout(work, name, edits, audit=True) as path:
            actual = suite(job, path, work)
            require(actual == ref["suite"], "audit " + name)
        out[name] = {
            "omitted": omitted,
            "changed_paths": changed_paths,
            "edits": digest(patch),
            "diff": digest(diff),
            "files": sorted(edits),
            "tests": actual["size"],
            "skipped": actual["skipped"],
        }
        print(name, len(edits), "files checked", flush=True)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--record", action="store_true")
    opt = p.parse_args()
    result = measure(opt.work.resolve())
    path = HERE / "feasibility.json"
    if opt.record:
        store(path, result)
    require(result == read(path), "feasibility drift")
