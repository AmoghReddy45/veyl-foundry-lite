"""Freeze the inputs, then run fresh Codex CLI sessions without scoring them."""

import argparse
import shutil
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from design import REPEATS, SPECS, indices, visible
from lab import PINS, PRIOR, ROOT, digest, read, require, snapshot_digest, store
import agent

CLI = "codex-cli 0.180.0-alpha.5.1"
PLAN = ROOT / "design-lock.json"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def schedule():
    return [
        (name + "-" + str(r), name)
        for r in range(1, REPEATS + 1)
        for name in sorted(SPECS, key=lambda s: digest(["round", r, s]))
    ]


def prompts():
    return {n: visible(n) for n in SPECS}


def design():
    current = [
        "pins.json",
        "parents.json",
        "controls.json",
        "boundaries.json",
        "requirements.txt",
        "PROTOCOL.md",
        "lab.py",
        "design.py",
        "cohort.py",
        "decisions.py",
    ]
    paths = [ROOT / p for p in current] + sorted((ROOT / "specs").glob("*.py"))
    paths.extend(
        PRIOR / f
        for f in (
            "runtime.py",
            "study.py",
            "agent.py",
            "patching.py",
            "policies.py",
            "worker.py",
        )
    )
    require(
        Counter(s.repo for s in SPECS.values()) == {n: 2 for n in PINS},
        "repository balance",
    )
    require(len(schedule()) == 72, "schedule size")
    return {
        "inputs": {
            str(p.relative_to(ROOT.parent)): digest(p.read_bytes()) for p in paths
        },
        "cli": CLI,
        "flags": agent.FLAGS,
        "seconds": agent.LIMIT,
        "parallelism": 3,
        "order": [key for key, name in schedule()],
        "prompts": {n: digest(agent.prompt(job)) for n, job in prompts().items()},
    }


def check():
    require(design() == read(PLAN), "prospective design mismatch")
    require(
        read(ROOT / "commitment.json") == {"design": digest(design())},
        "commitment drift",
    )
    data = read(ROOT / "controls.json")
    for n in SPECS:
        require(data[n]["pool"] == indices(n), "probe identity drift")
        require(
            set(data[n]["witnesses"]) - set(indices(n))
            and 0 not in data[n]["witnesses"],
            "mutation drift",
        )


def launch(work):
    check()
    cli = Path(shutil.which("codex"))
    require(
        subprocess.check_output([cli, "--version"], text=True).strip() == CLI,
        "CLI version",
    )
    require(
        not (work / "records/selection.json").exists(), "measurements already opened"
    )
    parents = read(ROOT / "parents.json")
    for n, control in parents.items():
        require(
            snapshot_digest(work / "snapshots" / n) == control["source"],
            "source drift " + n,
        )
    area = work / "collection"
    env = work / "venv"
    agent.jobs = prompts()
    for n, spec in SPECS.items():
        link = area / "trees" / n / "parent"
        link.parent.mkdir(parents=True, exist_ok=True)
        source = work / "snapshots" / spec.repo
        if not link.exists():
            link.symlink_to(source, target_is_directory=True)
        require(link.resolve() == source, "wrong parent")

    def one(pair):
        k, n = pair
        dest = work / "records/attempts" / (k + ".json")
        if dest.exists():
            return
        with tempfile.TemporaryDirectory(prefix="foundry-runtime-") as temp:
            isolated = Path(temp).resolve() / "venv"
            shutil.copytree(env, isolated, symlinks=True)
            start = now()
            try:
                item = agent.run_agent(area, k, n, isolated, cli)
            except RuntimeError:
                store(
                    work / "incidents" / (k + "-" + start.replace(":", "") + ".json"),
                    {
                        "id": k,
                        "started": start,
                        "ended": now(),
                        "reason": "pre-action CLI failure",
                    },
                )
                raise
            item.update(started=start, ended=now())
            store(dest, item)
            print(
                k,
                item["status"],
                item["seconds"],
                len(item["changes"]),
                "files",
                item["disallowed_changes"],
                "disallowed",
                flush=True,
            )

    # Dispatch bounded batches so an infrastructure outage cannot drain the queue.
    with ThreadPoolExecutor(3) as pool:
        jobs = schedule()
        for offset in range(0, len(jobs), 3):
            list(pool.map(one, jobs[offset : offset + 3]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        store(PLAN, design())
        store(ROOT / "commitment.json", {"design": digest(design())})
        check()
    else:
        launch(args.work.resolve())
