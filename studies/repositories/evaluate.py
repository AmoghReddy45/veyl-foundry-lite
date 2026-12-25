"""Lock predictions on completed submissions, then measure new tests in fresh trees."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from collect import DEV, DEV_MAX, LOW, ceiling, next_messages, schedule
from extend import extend
from jobs import jobs
from patching import HERE, amend, digest, messages, read, store
from policies import choose
from runtime import checkout, public, run
from study import check_lock, controls, require, roster, suite

CORE = ("short", "extended")
ARMS = (*CORE, "continued")


def last(row, arm):
    return row["arms"][arm][-1]["outcome"]


def expand(event, cap):
    return event["prefix"] if event["generated"] > cap else event["text"]


def validate(row, job, seed, name, cap, work=None):
    require(row["seed"] == seed and row["job"] == name, "trial identity")
    streams = row["streams"]
    require(set(row["arms"]) == set(CORE) and 1 <= len(streams) <= 3, "arms")
    require(streams[0]["max_tokens"] == cap, "unexpected initial budget")
    used = set()
    for event in streams:
        require(
            event["input"] > 0
            and 0 < event["generated"] <= event["max_tokens"]
            and event["seconds"] >= 0,
            "invalid model usage",
        )
        if event["generated"] >= LOW:
            require(
                isinstance(event["prefix"], str)
                and event["text"].startswith(event["prefix"]),
                "invalid prefix",
            )
    for arm, budget in zip(CORE, (LOW, cap), strict=True):
        turns = row["arms"][arm]
        require(
            turns
            and len(turns) == (1 if turns[0]["outcome"]["status"] == "pass" else 2),
            "repair rule",
        )
        if work:
            prompt = messages(work / "trees" / name / "parent", job)
            history = prompt
        for i, t in enumerate(turns):
            ix = t["stream"]
            require(0 <= ix < len(streams) and ((ix == 0) == (i == 0)), "stream index")
            used.add(ix)
            event = streams[ix]
            require(
                event["seed"] == seed + i * 100000
                and event["max_tokens"] in [LOW, cap]
                and event["max_tokens"] >= budget
                and t["tokens"] == min(budget, event["generated"]),
                "stream usage",
            )
            text = expand(event, budget)
            observed = t["outcome"]
            if observed["status"] == "invalid":
                require(
                    "diff" not in observed and isinstance(observed["detail"], str),
                    "invalid edit evidence",
                )
            else:
                detail = observed["detail"]
                status = (
                    "error"
                    if "error" in detail
                    else "pass"
                    if digest(detail) == digest({"result": job["expected"]})
                    else "reject"
                )
                require(
                    status == observed["status"]
                    and bool(observed["diff"])
                    and set(observed["files"]) <= set(job["files"]),
                    "public status",
                )
            if work:
                require(digest(history) == event["prompt"], "prompt drift: " + name)
                new = public(work, name, job, text)
                require(
                    digest(new) == digest(observed),
                    f"public replay drift {name} {seed} {arm} {i}",
                )
                history = next_messages(prompt, {"text": text, "outcome": new})
    require(used == set(range(len(streams))), "extra stream")
    a, b = [row["arms"][arm] for arm in CORE]
    if streams[0]["generated"] <= LOW:
        require(
            a[0] == b[0] and [t["stream"] for t in a] == [t["stream"] for t in b],
            "identical prompt prefix mismatch",
        )
    elif len(a) == len(b) == 2:
        require(a[1]["stream"] != b[1]["stream"], "different repair histories")


def trials(folder, work=None):
    lock = check_lock()
    require(lock["model"] == digest(read(folder / "model.json")), "model drift")
    for group, batch, dev in [("development", DEV, True), ("evaluation", jobs, False)]:
        rows = {}
        for name, job, seed in schedule(batch, dev):
            key = f"{name}-{seed}"
            row = read(folder / group / (key + ".json"))
            validate(row, job, seed, name, DEV_MAX if dev else lock["cap"], work)
            rows[key] = row
        require(
            {p.name for p in (folder / group).iterdir()} == {k + ".json" for k in rows},
            "incomplete trial inventory",
        )
        if dev:
            require(
                digest(rows) == lock["calibration"]
                and ceiling(rows.values()) == lock["cap"],
                "development drift",
            )
        else:
            require(list(rows) == lock["order"], "plan mismatch")
            refs = read(HERE / "controls.json")
            for row in rows.values():
                require(
                    refs[row["job"]]["prompt"] == row["streams"][0]["prompt"],
                    "context drift",
                )
    require(
        read(HERE / "continuation.json")["implementation"]
        == digest((HERE / "extend.py").read_bytes()),
        "extension protocol drift",
    )
    require(
        {p.name for p in (folder / "continuation").iterdir()}
        == {k + ".json" for k in rows},
        "continuation inventory",
    )
    return {
        k: extend(r, read(folder / "continuation" / (k + ".json")), lock["cap"], work)
        for k, r in rows.items()
    }


def qualifying(rows, arm):
    return {
        k: digest([r["job"], last(r, arm)["diff"]])
        for k, r in rows.items()
        if last(r, arm)["status"] == "pass"
    }


def choices(rows, outputs):
    selected = {}
    for arm in ARMS:
        mapping = qualifying(rows, arm)
        selected[arm] = {
            name: choose(
                job,
                [outputs[sha] for k, sha in mapping.items() if rows[k]["job"] == name],
            )
            for name, job in jobs.items()
        }
    return selected


def observe(work, folder, dest, live):
    rows = trials(folder, work if live else None)
    patches = {}
    for arm in ARMS:
        for key, sha in qualifying(rows, arm).items():
            row = rows[key]
            job = row["job"]
            turn = row["arms"][arm][-1]
            stream = row["streams"][turn["stream"]]
            text = expand(stream, LOW if arm == "short" else check_lock()["cap"])
            changed, diff = amend(work / "trees" / job / "parent", jobs[job], text)
            require(last(row, arm)["diff"] == diff, "patch drift")
            patches[sha] = (job, changed)
    observations = {}
    for sha, (name, changes) in patches.items():
        job = jobs[name]
        with checkout(work, name, changes) as path:
            observations[sha] = [
                run(job, path, work / "venv/bin/python", probe=probe)
                for probe in job["probes"]
            ]
    selection = {
        "outputs": observations,
        "plans": choices(rows, observations),
        "trials": digest(rows),
    }
    store(dest / "selection.json", selection)
    print("Locked both policies for", len(patches), "unique source diffs.", flush=True)
    evidence = {}
    base = read(HERE / "controls.json")
    for sha, (name, changes) in patches.items():
        with checkout(work, name, changes, audit=True) as path:
            actual = suite(jobs[name], path, work)
        if roster(actual) != roster(base[name]["target"]["suite"]):
            raise RuntimeError(
                f"Test roster changed at {name} {sha}. Suspend scoring for inspection."
            )
        evidence[sha] = actual
        print("Measured", name, sha[:10], len(actual["failed"]), "failures", flush=True)
    store(dest / "audit.json", {"selection": digest(selection), "suites": evidence})


def load_run(folder):
    rows = trials(folder)
    s = read(folder / "selection.json")
    a = read(folder / "audit.json")
    require(a["selection"] == digest(s) and s["trials"] == digest(rows), "broken chain")
    expected = {
        v: rows[k]["job"] for arm in ARMS for k, v in qualifying(rows, arm).items()
    }
    require(set(s["outputs"]) == set(a["suites"]) == set(expected), "patch inventory")
    base = read(HERE / "controls.json")
    for key, name in expected.items():
        require(
            all(
                isinstance(x, dict)
                and (set(x) == {"result"} or set(x) == {"error", "at"})
                for x in s["outputs"][key]
            ),
            "bad observation",
        )
        actual = a["suites"][key]
        require(
            roster(actual) == roster(base[name]["target"]["suite"]), "test coverage"
        )
        require(
            actual["failed"] == sorted(set(actual["failed"]))
            and len(actual["failed"]) + len(actual["skipped"]) <= actual["size"],
            "failed test list",
        )
    require(choices(rows, s["outputs"]) == s["plans"], "choice drift")
    return rows, s, a["suites"], base


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    work = args.work.resolve()
    if args.record:
        observe(work, work / "records", work / "records", False)
    else:
        require(digest(controls(work)) == check_lock()["controls"], "control drift")
        with TemporaryDirectory() as d:
            folder = HERE / "records"
            observe(work, folder, Path(d), True)
            for name in ["selection.json", "audit.json"]:
                require(
                    digest(read(folder / name)) == digest(read(Path(d) / name)),
                    name + " drift",
                )
        print(
            "Replayed all development and held-out interactions, probes and reserved tests."
        )
