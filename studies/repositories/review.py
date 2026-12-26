"""Prepare a local, randomized human-review queue. No decisions or messages are sent."""

import argparse
import secrets
from pathlib import Path

from agent_audit import attempts, gate
from agent_audit import verify as verify_agents
from analysis import verify
from evaluate import ARMS, last, load_run, qualifying
from jobs import jobs
from patching import HERE, digest, read, store
from stateful import summary
from study import require


def inventory():
    verify(HERE / "records")
    verify_agents(HERE / "agents")
    rows, _, suites, _ = load_run(HERE / "records")
    agents = attempts(HERE / "agents")
    visible = read(HERE / "agents/selection.json")["visible"]
    incremental = HERE / "incremental"
    require(
        summary(incremental, rows, suites) == read(incremental / "results.json"),
        "working-copy drift",
    )
    items = {}

    def add(name, diff, origin):
        key = digest([name, diff])
        item = items.setdefault(key, {"name": name, "diff": diff, "origins": []})
        item["origins"].append(origin)

    for arm in ARMS:
        for key in qualifying(rows, arm):
            row = rows[key]
            add(row["job"], last(row, arm)["diff"], [arm, key])
    for key in qualifying(gate(agents, visible), "codex"):
        t = agents[key]
        add(t["job"], t["diff"], ["codex", key])
    for file in (incremental / "attempts").glob("*.json"):
        outcome = read(file)["outcome"]
        if outcome["status"] == "pass":
            add(rows[file.stem]["job"], outcome["diff"], ["incremental", file.stem])
    return items


def prepare(dest, items):
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    keys = list(items)
    secrets.SystemRandom().shuffle(keys)
    owner = {}
    for key in keys:
        item = items[key]
        job = jobs[item["name"]]
        ident = secrets.token_hex(8)
        packet = {
            "case": ident,
            "package": job["repo"],
            "parent": job["parent"],
            "request": job["request"],
            "example": job["public"],
            "expected": job["expected"],
            "patch": item["diff"],
            "review": {
                "decision": None,
                "requirement": None,
                "evidence": None,
                "counterexample": None,
                "uncertainty": None,
            },
        }
        store(dest / "review" / (ident + ".json"), packet)
        owner[ident] = {"patch": key, "origins": item["origins"]}
    store(dest / "coordinator" / "key.json", owner)
    require(
        len(owner) == len(items) == len(list((dest / "review").glob("*.json"))),
        "packet count",
    )
    print(len(owner), "unadjudicated packets. Keep coordinator/key.json separate.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    prepare(p.parse_args().destination, inventory())
