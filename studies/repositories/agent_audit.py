"""Apply complete CLI submissions to fresh parents and rerun the common evaluation."""

import argparse
import csv
import difflib
import io
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from agent import allowed, plan, schedule
from analysis import compare, manifest, num
from evaluate import qualifying
from jobs import jobs
from patching import HERE, digest, read, store
from policies import choose
from runtime import checkout, run
from study import check_lock, require, roster, suite

ARM = "codex"


def attempts(folder):
    lock = read(HERE / "agent.json")
    require(plan() == lock, "CLI plan drift")
    ids = {k for k, n in schedule()}
    require(
        {p.name for p in (folder / "attempts").iterdir()} == {k + ".json" for k in ids},
        "CLI inventory",
    )
    rows = {}
    for k, name in schedule():
        t = read(folder / "attempts" / (k + ".json"))
        require(
            t["id"] == k and t["job"] == name and t["prompt"] == lock["prompts"][name],
            "session identity",
        )
        require(
            t["status"] in ("timeout", "interrupted", "complete") and t["seconds"] > 0,
            "bad status",
        )
        require(
            not (set(t["tools"]) - {"command_execution", "file_change"}),
            "unexpected tools",
        )
        require(all(v >= 0 for v in t["usage"].values()), "invalid usage")
        require(all(allowed(jobs[name], f) for f in t["changes"]), "file scope")
        require(bool(t["changes"]) == bool(t["diff"]), "diff mismatch")
        rows[k] = t
    return rows


def restore(base, t):
    output = {}
    diff = []
    for f, edits in sorted(t["changes"].items()):
        path = base / f
        require(
            allowed(jobs[t["job"]], f)
            and path.resolve().is_relative_to(base.resolve())
            and path.is_file()
            and not path.is_symlink(),
            "invalid source path",
        )
        lines = path.read_text().splitlines(True)
        buf = lines.copy()
        bound = len(lines)
        for i, j, body in reversed(edits):
            require(0 <= i <= j <= bound, "edit out of range")
            buf[i:j] = body
            bound = i
        output[f] = "".join(buf)
        require(lines != buf, "unchanged file")
        diff.extend(difflib.unified_diff(lines, buf, "a/" + f, "b/" + f))
    require("".join(diff) == t["diff"], "source mismatch")
    return output


def public(work, t):
    job = jobs[t["job"]]
    source = restore(work / "trees" / t["job"] / "parent", t)
    if t["disallowed_changes"] or not source:
        return {
            "detail": "out of scope" if t["disallowed_changes"] else "no edit"
        }, None
    try:
        for file, code in source.items():
            compile(code, file, "exec")
    except (SyntaxError, ValueError):
        return {"detail": "invalid Python"}, None
    with checkout(work, t["job"], source) as path:
        result = run(job, path, work / "venv/bin/python", probe=job["public"])
    return result, source


def gate(submissions, visible):
    rows = {}
    require(set(submissions) == set(visible), "gate inventory")
    for k, t in submissions.items():
        name = t["job"]
        detail = visible[k]
        if "detail" in detail:
            status = "invalid"
        elif "error" in detail:
            status = "error"
        elif digest(detail) == digest({"result": jobs[name]["expected"]}):
            status = "pass"
        else:
            status = "reject"
        if not t["changes"] or t["disallowed_changes"]:
            require(status == "invalid", "ineligible edit")
        outcome = {"status": status, "diff": t["diff"], "detail": detail}
        rows[k] = {"job": name, "arms": {ARM: [{"outcome": outcome}]}}
    return rows


def plans(rows, outputs):
    ids = qualifying(rows, ARM)
    require(set(outputs) == set(ids.values()), "missing probe results")
    return {
        name: choose(
            job, [outputs[v] for k, v in ids.items() if rows[k]["job"] == name]
        )
        for name, job in jobs.items()
    }


def observe(work, folder, dest):
    check_lock()
    entries = attempts(folder)
    visible = {}
    files = {}
    for k, t in entries.items():
        visible[k], files[k] = public(work, t)
    rows = gate(entries, visible)
    patches = {v: (rows[k]["job"], files[k]) for k, v in qualifying(rows, ARM).items()}
    outputs = {}
    for sha, (name, changes) in patches.items():
        job = jobs[name]
        with checkout(work, name, changes) as path:
            outputs[sha] = [
                run(job, path, work / "venv/bin/python", probe=q) for q in job["probes"]
            ]
    selection = {
        "outputs": outputs,
        "visible": visible,
        "plans": plans(rows, outputs),
        "attempts": digest(entries),
    }
    store(dest / "selection.json", selection)
    print(
        "Saved agent choices for", len(patches), "distinct public passers", flush=True
    )
    controls = read(HERE / "controls.json")
    audits = {}
    for sha, (name, changes) in patches.items():
        with checkout(work, name, changes, audit=True) as path:
            actual = suite(jobs[name], path, work)
        require(
            roster(actual) == roster(controls[name]["target"]["suite"]), "roster drift"
        )
        audits[sha] = actual
        print(name, sha[:10], len(actual["failed"]), "failures", flush=True)
    store(dest / "audit.json", {"selection": digest(selection), "suites": audits})


def analyze(folder):
    entries = attempts(folder)
    selection = read(folder / "selection.json")
    audit = read(folder / "audit.json")
    controls = read(HERE / "controls.json")
    tests = read(HERE / "tests.json")
    require(
        selection["attempts"] == digest(entries)
        and audit["selection"] == digest(selection),
        "agent evidence drift",
    )
    rows = gate(entries, selection["visible"])
    require(selection["plans"] == plans(rows, selection["outputs"]), "decision drift")
    ids = qualifying(rows, ARM)
    suites = audit["suites"]
    require(set(suites) == set(ids.values()), "audit inventory")
    records = []
    usage = Counter()
    for k, t in entries.items():
        sha = ids.get(k)
        n = t["job"]
        if sha:
            actual = suites[sha]
            require(
                roster(actual) == roster(controls[n]["target"]["suite"]),
                "test coverage",
            )
            require(
                actual["failed"] == sorted(set(actual["failed"]))
                and set(actual["failed"]) <= set(tests[n]) - set(actual["skipped"]),
                "unknown failed test",
            )
        usage.update(t["usage"])
        records.append(
            {
                "id": k,
                "job": n,
                "session": t["status"],
                "seconds": t["seconds"],
                "files": len(t["changes"]),
                "disallowed": t["disallowed_changes"],
                "commands": t["tools"].get("command_execution", 0),
                "public": rows[k]["arms"][ARM][0]["outcome"]["status"],
                "audit": ("fail" if suites[sha]["failed"] else "pass")
                if sha
                else "untested",
                "failures": len(suites[sha]["failed"]) if sha else "",
                "patch": sha or "",
            }
        )
    report = num(
        {
            "sessions": dict(Counter(t["session"] for t in records)),
            "public": dict(Counter(t["public"] for t in records)),
            "audits": dict(Counter(t["audit"] for t in records)),
            "unique": len(suites),
            "multifile": sum(v["files"] > 1 and bool(v["patch"]) for v in records),
            "seconds": sum(t["seconds"] for t in records),
            "usage": dict(usage),
            "policies": {
                mode: compare(rows, ARM, selection, suites, controls, mode)
                for mode in ("primary", "unique", "informative")
            },
        }
    )
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return report, output.getvalue()


def verify(folder):
    require(manifest(folder) == read(folder / "manifest.json"), "agent manifest drift")
    report, table = analyze(folder)
    require(
        digest(report) == digest(read(folder / "results.json")), "agent report drift"
    )
    require(table == (folder / "attempts.csv").read_text(), "agent CSV drift")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    folder = (args.work.resolve() if args.record else HERE) / "agents"
    if args.record:
        observe(args.work.resolve(), folder, folder)
        result, table = analyze(folder)
        store(folder / "results.json", result)
        with (folder / "attempts.csv").open("x") as f:
            f.write(table)
        store(folder / "manifest.json", manifest(folder))
    elif args.work:
        with TemporaryDirectory() as d:
            observe(args.work.resolve(), folder, Path(d))
            for name in ("selection.json", "audit.json"):
                require(
                    digest(read(Path(d) / name)) == digest(read(folder / name)),
                    "agent replay drift " + name,
                )
    report = verify(folder)
    print(report["sessions"], report["public"], report["audits"])
