"""Exploratory third turn on a working copy versus a full replacement."""

import argparse
import difflib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from collect import MODEL, Engine
from evaluate import last, load_run
from jobs import jobs
from patching import HERE, amend, digest, messages, read, store
from runtime import checkout, run
from study import check_lock, require, roster, suite

NOTE = """The numbered source is now the WORKING COPY with your previous edits applied.
The public check failed. Make a focused incremental fix. Preserve everything already correct.
Only supply replacements against the CURRENT line numbers. Include @@ END.
Public tool feedback follows.
"""


def shift(job, text):
    """Map original windows to edited line numbers, retaining access to the same regions."""
    sizes = [[0] * len(windows) for windows in job["windows"]]
    slot = None
    for line in text.splitlines():
        if line.strip() == "@@ END":
            break
        if line.startswith("```"):
            continue
        if line.startswith("@@"):
            h = re.fullmatch(r"@@\s+([A-Z])\s+(\d+)\s+(\d+)\s*", line)
            index = ord(h[1]) - 65
            a, b = int(h[2]), int(h[3])
            k = next(
                i
                for i, (lo, hi) in enumerate(job["windows"][index])
                if lo <= a <= b <= hi
            )
            sizes[index][k] -= b - a + 1
            slot = index, k
        elif slot is not None:
            sizes[slot[0]][slot[1]] += 1
    mapped = []
    for windows, offsets in zip(job["windows"], sizes, strict=True):
        delta = 0
        result = []
        for (lo, hi), n in zip(windows, offsets, strict=True):
            if hi + n >= lo:
                result.append((lo + delta, hi + delta + n))
            delta += n
        mapped.append(result)
    return {**job, "windows": mapped}


def eligible(row):
    return last(row, "extended")["status"] in ("reject", "error")


def edits(work, row):
    name = row["job"]
    turn = row["arms"]["extended"][-1]
    text = row["streams"][turn["stream"]]["text"]
    updates, diff = amend(work / "trees" / name / "parent", jobs[name], text)
    require(last(row, "extended")["diff"] == diff, "prior edit drift")
    return updates, shift(jobs[name], text)


def combined(parent, job, changes):
    net = {}
    diff = []
    for f in job["files"]:
        if f not in changes:
            continue
        prior = (parent / f).read_text()
        if changes[f] != prior:
            net[f] = changes[f]
            diff.extend(
                difflib.unified_diff(
                    prior.splitlines(True),
                    changes[f].splitlines(True),
                    "a/" + f,
                    "b/" + f,
                )
            )
    return net, "".join(diff)


def attempt(work, row, engine=None, saved=None):
    name = row["job"]
    prior = last(row, "extended")
    changes, job = edits(work, row)
    seed = row["seed"] + 200000
    cap = check_lock()["cap"]
    with checkout(work, name, changes) as tree:
        prompt = messages(tree, job)
        prompt[1]["content"] += (
            "\n" + NOTE + json.dumps(prior["detail"], ensure_ascii=False)[:750]
        )
        stream = engine.generate(prompt, seed, cap) if engine else saved["stream"]
        require(digest(prompt) == stream["prompt"], "working copy prompt drift")
        updated = public_from_copy(work, name, job, tree, changes, stream["text"])
    return {"prior": digest(prior), "stream": stream, "outcome": updated}


def public_from_copy(work, name, job, tree, changes, text):
    try:
        update, _ = amend(tree, job, text)
    except ValueError as exc:
        return {"status": "invalid", "detail": str(exc)}
    net, diff = combined(work / "trees" / name / "parent", job, {**changes, **update})
    if not net:
        return {"status": "invalid", "detail": "all changes reverted"}
    with checkout(work, name, net) as path:
        obs = run(job, path, work / "venv/bin/python", probe=job["public"])
    status = (
        "pass"
        if digest(obs) == digest({"result": job["expected"]})
        else "error"
        if "error" in obs
        else "reject"
    )
    return {"status": status, "detail": obs, "diff": diff, "files": sorted(net)}


def generate(work, models):
    from collect import schedule

    engine = Engine(models / MODEL)
    require(digest(engine.env) == check_lock()["model"], "model drift")
    require(not (work / "incremental" / "audit.json").exists(), "already scored")
    for name, _, seed in schedule(jobs, False):
        file = f"{name}-{seed}.json"
        row = read(work / "records" / "evaluation" / file)
        dest = work / "incremental" / "attempts" / file
        if eligible(row) and not dest.exists():
            store(dest, attempt(work, row, engine))
            print("Working copy", file, flush=True)


def score(work, rows, folder, dest, live):
    refs = read(HERE / "controls.json")
    measured = {}
    for k, row in rows.items():
        if not eligible(row):
            continue
        result = read(folder / "attempts" / (k + ".json"))
        if live:
            require(
                digest(attempt(work, row, saved=result)) == digest(result),
                "replay drift " + k,
            )
        end = result["outcome"]
        if end["status"] != "pass":
            continue
        name = row["job"]
        sha = digest([name, end["diff"]])
        if sha in measured:
            continue
        prior, job = edits(work, row)
        with checkout(work, name, prior) as path:
            new, _ = amend(path, job, result["stream"]["text"])
        net, diff = combined(work / "trees" / name / "parent", job, {**prior, **new})
        require(end["diff"] == diff, "incremental patch drift")
        with checkout(work, name, net, audit=True) as path:
            actual = suite(job, path, work)
        require(
            roster(actual) == roster(refs[name]["target"]["suite"]),
            "unexpected audit roster",
        )
        measured[sha] = actual
    store(dest / "audit.json", measured)


def summary(folder, rows, original):
    audit = read(folder / "audit.json")
    keys = {k for k, r in rows.items() if eligible(r)}
    require(
        {p.stem for p in (folder / "attempts").glob("*.json")} == keys,
        "incomplete incremental cohort",
    )
    rosters = read(HERE / "tests.json")
    controls = read(HERE / "controls.json")
    seen = set()
    details = {}
    for k in sorted(keys):
        row = rows[k]
        name = row["job"]
        extra = read(folder / "attempts" / (k + ".json"))
        require(extra["prior"] == digest(last(row, "extended")), "wrong working copy")
        fresh = extra["stream"]
        prior = row["arms"]["continued"][2]
        same = row["streams"][prior["stream"]]
        require(
            fresh["seed"] == same["seed"] == row["seed"] + 200000
            and fresh["max_tokens"] == same["max_tokens"] == check_lock()["cap"],
            "turn mismatch",
        )
        require(
            0 < fresh["generated"] <= fresh["max_tokens"] and fresh["input"] > 0,
            "usage",
        )
        out = {}
        for label, end, s, mapping in [
            ("rewrite", prior["outcome"], same, original),
            ("incremental", extra["outcome"], fresh, audit),
        ]:
            passed = end["status"] == "pass"
            require(
                passed
                == (
                    digest(end["detail"]) == digest({"result": jobs[name]["expected"]})
                ),
                "visible mismatch",
            )
            sha = digest([name, end["diff"]]) if passed else None
            if passed:
                if label == "incremental":
                    seen.add(sha)
                test = mapping[sha]
                require(
                    roster(test) == roster(controls[name]["target"]["suite"])
                    and set(test["failed"]) <= set(rosters[name]),
                    "audit drift",
                )
            out[label] = {
                "qualified": passed,
                "audited_pass": passed and not mapping[sha]["failed"],
                "patch": sha,
                "tokens": s["generated"],
                "input": s["input"],
            }
        details[k] = out
    require(seen == set(audit), "unexpected incremental audit")
    totals = {
        label: {
            m: sum(t[label][m] for t in details.values())
            for m in ("qualified", "audited_pass", "tokens", "input")
        }
        for label in ("rewrite", "incremental")
    }
    return {"ids": details, "n": len(keys), "totals": totals}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--generate", type=Path, metavar="MODELS")
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    lock = read(HERE / "stateful.json")
    require(
        lock["implementation"] == digest(Path(__file__).read_bytes()),
        "incremental design drift",
    )
    if args.generate:
        generate(args.work.resolve(), args.generate)
    else:
        root = args.work.resolve() if args.record else HERE
        rows, _, suites, _ = load_run(root / "records")
        folder = root / "incremental"
        if args.record:
            score(root, rows, folder, folder, False)
        elif args.work:
            with TemporaryDirectory() as temp:
                score(args.work.resolve(), rows, folder, Path(temp), True)
                require(
                    read(Path(temp) / "audit.json") == read(folder / "audit.json"),
                    "audit replay drift",
                )
        report = summary(folder, rows, suites)
        if args.record:
            store(folder / "results.json", report)
        require(read(folder / "results.json") == report, "incremental results drift")
        files = {
            p.name: digest(read(p))
            for p in sorted((folder / "attempts").glob("*.json"))
        }
        manifest = {
            "attempts": files,
            "results": digest(report),
            "audit": digest(read(folder / "audit.json")),
        }
        if args.record:
            store(folder / "manifest.json", manifest)
        require(read(folder / "manifest.json") == manifest, "incremental records drift")
        print(report["n"], "matched third turns", report["totals"])
