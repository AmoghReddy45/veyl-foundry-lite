"""Control checks, locked inputs and repeated scoring in pinned checkouts."""

import argparse
from pathlib import Path
from collect import ceiling, schedule
from development import DEV
from jobs import jobs
from runtime import run, checkout, prepare
from patching import digest, HERE, read, store, messages

FILES = [
    "CALIBRATION.md",
    "PROTOCOL.md",
    "requirements.txt",
    "jobs.py",
    "pins.json",
    "development.py",
    "patching.py",
    "worker.py",
    "runtime.py",
    "collect.py",
    "study.py",
    "policies.py",
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def hashes():
    return {name: digest((HERE / name).read_bytes()) for name in FILES}


def check_lock():
    lock = read(HERE / "lock.json")
    require(lock["files"] == hashes(), "protocol drift")
    require(lock["controls"] == digest(read(HERE / "controls.json")), "control drift")
    return lock


def suite(job, path, work):
    raw = run(job, path, work / "venv/bin/python", tests=job["tests"])
    if (
        "error" in raw
        or raw["rc"] not in [0, 1]
        or raw["collection_errors"]
        or not raw["tests"]
    ):
        raise RuntimeError(
            f"incomplete test collection {raw.get('error', raw.get('collection_errors'))}"
        )
    events = raw["tests"]
    failed = sorted(test for test, v in events.items() if v == "failed")
    require(
        raw["rc"] == int(bool(failed))
        and set(events.values()) <= {"passed", "failed", "skipped"},
        "inconsistent pytest results",
    )
    return dict(
        roster=digest(sorted(events)),
        size=len(events),
        failed=failed,
        skipped=sorted(test for test, v in events.items() if v == "skipped"),
    )


def roster(status):
    return [status[k] for k in ["roster", "size", "skipped"]]


def controls(work):
    out = {}
    for name, job in jobs.items():
        prepare(work, name)
        trees = work / "trees" / name
        pair = {}
        for kind in ("parent", "target"):
            files = {f: (trees / kind / f).read_text() for f in job["files"]}
            with checkout(work, name, files, audit=True) as path:
                result = suite(job, path, work)
            with checkout(work, name, files) as path:
                query = lambda script: run(
                    job, path, work / "venv/bin/python", probe=script
                )
                visible = query(job["public"])
                probes = [query(script) for script in job["probes"]]
            good = kind == "target"
            require(
                (digest(visible) == digest({"result": job["expected"]})) == good,
                f"{kind} smoke {name}: {visible}",
            )
            require(bool(result["failed"]) != good, f"{kind} suite {name}")
            if good:
                require(
                    len(probes) == 6 and all("result" in q for q in probes),
                    "bad oracle",
                )
            pair[kind] = dict(
                source=digest(files), visible=visible, probes=probes, suite=result
            )
        require(
            roster(pair["parent"]["suite"]) == roster(pair["target"]["suite"]),
            "test roster mismatch",
        )
        pair["prompt"] = digest(messages(trees / "parent", job))
        out[name] = pair
        print(
            name,
            pair["target"]["suite"]["size"],
            "nodes,",
            len(pair["parent"]["suite"]["failed"]),
            "parent failures",
            flush=True,
        )
    return out


def freeze(work, measured):
    records = work / "records"
    calibration = {
        f"{n}-{seed}": read(records / "development" / f"{n}-{seed}.json")
        for n, _, seed in schedule(DEV, True)
    }
    cap = ceiling(calibration.values())
    store(HERE / "controls.json", measured)
    store(
        HERE / "lock.json",
        dict(
            files=hashes(),
            controls=digest(measured),
            cap=cap,
            calibration=digest(calibration),
            model=digest(read(records / "model.json")),
            order=[f"{n}-{seed}" for n, _, seed in schedule(jobs, False)],
        ),
    )
    check_lock()
    print("Locked", cap)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--freeze", action="store_true")
    args = p.parse_args()
    root = args.work.resolve()
    result = controls(root)
    if args.freeze:
        freeze(root, result)
    else:
        require(digest(result) == check_lock()["controls"], "control mismatch")
