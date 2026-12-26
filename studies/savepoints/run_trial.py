"""Freeze the design. Only a deliberate --collect launches signed-in sessions."""

import argparse
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from parents import ROOT, PREV, PRIOR, PINS, read, digest, store, require, sources
from requests_panel import jobs
from episodes import panel
import agent

CLI = "codex-cli 0.180.0-alpha.5.1"
TASKS = jobs(PINS)
ORDER = [
    (name + "-" + str(i), name)
    for i in range(1, 4)
    for name in sorted(PINS, key=lambda n: digest(["history", i, n]))
]
LOCAL = [
    "pins.json",
    "parents.json",
    "controls.json",
    "requirements.txt",
    "PROTOCOL.md",
    "parents.py",
    "bench.py",
    "fixtures.py",
    "episodes.py",
    "requests_panel.py",
    "run_trial.py",
    "evaluate_history.py",
    "decisions_history.py",
]
SHARED = [
    "worker.py",
    "agent.py",
    "patching.py",
    "policies.py",
    "study.py",
    "runtime.py",
]


def design():
    paths = [ROOT / f for f in LOCAL] + [PRIOR / f for f in SHARED] + [PREV / "lab.py"]
    return {
        "hashes": {
            str(p.relative_to(ROOT.parent)): digest(p.read_bytes()) for p in paths
        },
        "schedule": [k for k, n in ORDER],
        "cli": CLI,
        "settings": agent.FLAGS,
        "limit": agent.LIMIT,
        "batch": 3,
        "prompts": {n: digest(agent.prompt(j)) for n, j in TASKS.items()},
        "panel": digest(panel()),
    }


def verify():
    lock = design()
    require(lock == read(ROOT / "design.json"), "design drift")
    require(
        read(ROOT / "commitment.json") == {"design": digest(lock)}, "commitment drift"
    )
    require(len(ORDER) == len(set(ORDER)) == 30, "wrong schedule")
    return lock


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def collect(work):
    verify()
    sources(work)
    cli = Path(shutil.which("codex"))
    require(
        subprocess.check_output([cli, "--version"], text=True).strip() == CLI,
        "wrong CLI",
    )
    require(not (work / "records/selection.json").exists(), "already measured")
    agent.jobs = TASKS
    area = work / "generation"
    for name in TASKS:
        tree = area / "trees" / name / "parent"
        tree.parent.mkdir(parents=True, exist_ok=True)
        expected = work / "snapshots" / name
        if not tree.exists():
            tree.symlink_to(expected, target_is_directory=True)
        require(tree.resolve() == expected, "wrong source")

    def one(pair):
        key, name = pair
        out = work / "records/attempts" / (key + ".json")
        if out.exists():
            return
        with tempfile.TemporaryDirectory() as temp:
            env = Path(temp).resolve() / "venv"
            shutil.copytree(work / "venv", env, symlinks=True)
            start = now()
            try:
                row = agent.run_agent(area, key, name, env, cli)
            except RuntimeError:
                store(
                    work / "incidents" / (key + "-" + start.replace(":", "") + ".json"),
                    {"key": key, "started": start, "stopped": now()},
                )
                raise
            row.update(started=start, ended=now())
            store(out, row)
            print(
                key,
                row["status"],
                row["seconds"],
                len(row["changes"]),
                "files",
                row["disallowed_changes"],
                "disallowed",
                flush=True,
            )

    with ThreadPoolExecutor(3) as pool:
        for j in range(0, len(ORDER), 3):
            list(pool.map(one, ORDER[j : j + 3]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    actions = p.add_mutually_exclusive_group()
    actions.add_argument("--freeze", action="store_true")
    actions.add_argument("--collect", type=Path)
    a = p.parse_args()
    if a.freeze:
        obj = design()
        store(ROOT / "design.json", obj)
        store(ROOT / "commitment.json", {"design": digest(obj)})
    if a.collect:
        collect(a.collect.resolve())
    else:
        print(digest(verify()))
