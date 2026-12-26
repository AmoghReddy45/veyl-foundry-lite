"""Build a self-contained, read-only explorer from the verified measurements."""

import argparse
import json

from agent_audit import attempts, gate
from agent_audit import verify as verify_agents
from analysis import verify
from evaluate import ARMS, last, load_run
from jobs import jobs
from patching import HERE, digest, read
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
    folder = HERE / "agents"
    codex = verify_agents(folder)
    allocation = read(folder / "selection.json")
    agents = attempts(folder)
    graded = gate(agents, allocation["visible"])
    for repo in repos.values():
        repo["agentCases"] = {}
    for key, t in agents.items():
        end = last(graded[key], "codex")
        code = digest([t["job"], t["diff"]])
        diffs[code] = t["diff"]
        repos[t["job"]]["agentCases"][key] = {
            "codex": {
                "id": code,
                "status": end["status"],
                "session": t["status"],
                "seconds": t["seconds"],
                "commands": t["tools"].get("command_execution", 0),
                "responses": [
                    [t["usage"].get("output_tokens"), end["status"], end["detail"]]
                ],
            }
        }
    p = codex["policies"]["primary"]
    methods["codex"] = {
        k: p[k] for k in ("strategies", "paired", "repos", "n", "passed")
    }
    report["counts"]["codex"] = {
        "attempts": len(agents),
        "qualified": p["n"],
        "audited_pass": p["passed"],
        "regressed": p["n"] - p["passed"],
        "multifile": codex["multifile"],
    }
    return {
        "stats": report["counts"],
        "methods": methods,
        "repos": repos,
        "diffs": diffs,
        "plans": {**selection["plans"], "codex": allocation["plans"]},
        "probes": {**selection["outputs"], **allocation["outputs"]},
        "suites": {**suites, **read(folder / "audit.json")["suites"]},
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
