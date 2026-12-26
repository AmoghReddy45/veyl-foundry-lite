"""Separate visible and probe measurements from the reserved continuation audit."""

import argparse
import difflib
import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from parents import ROOT, PINS, read, require, store, digest, lab, sources
from run_trial import verify, ORDER, TASKS
from bench import measure, worker
from decisions_history import choices, SIDES
from agent import allowed


def inventory(folder):
    lock = verify()
    require(
        {p.name for p in (folder / "attempts").iterdir()}
        == {k + ".json" for k, n in ORDER},
        "wrong inventory",
    )
    rows = {}
    for k, n in ORDER:
        t = read(folder / "attempts" / (k + ".json"))
        require(
            (t["id"], t["job"], t["prompt"]) == (k, n, lock["prompts"][n]),
            "bad prompt or session",
        )
        require(
            t["status"] in ("complete", "interrupted", "timeout") and t["seconds"] > 0,
            "bad event",
        )
        require(
            datetime.fromisoformat(t["started"]) <= datetime.fromisoformat(t["ended"]),
            "timeline",
        )
        require(
            set(t["tools"]) <= {"command_execution", "file_change"}, "unexpected tool"
        )
        require(
            all(isinstance(v, int) and v >= 0 for v in t["usage"].values()),
            "usage drift",
        )
        require(
            bool(t["diff"]) == bool(t["changes"]) and t["disallowed_changes"] >= 0,
            "scope drift",
        )
        require(all(allowed(PINS[n], f) for f in t["changes"]), "bad path")
        rows[k] = t
    return rows


def restore(base, t):
    diff = []
    results = {}
    for f, edits in sorted(t["changes"].items()):
        path = base / f
        require(
            allowed(PINS[t["job"]], f)
            and path.is_file()
            and not path.is_symlink()
            and path.resolve().is_relative_to(base.resolve()),
            "disallowed target",
        )
        before = path.read_text().splitlines(True)
        after = before[:]
        max_index = len(before)
        for i, j, lines in reversed(edits):
            require(0 <= i <= j <= max_index and type(lines) is list, "bad range")
            after[i:j] = lines
            max_index = i
        require(before != after, "empty edit")
        diff.extend(difflib.unified_diff(before, after, "a/" + f, "b/" + f))
        results[f] = "".join(after)
    require("".join(diff) == t["diff"], "diff mismatch")
    return results


@contextmanager
def patch(work, t):
    base = work / "snapshots" / t["job"]
    sources = restore(base, t)
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp).resolve() / "source"
        shutil.copytree(base, tree)
        for f, src in sources.items():
            (tree / f).write_text(src)
        yield tree


def gate(t, seen):
    n = t["job"]
    if t["disallowed_changes"]:
        reason = "scope"
    elif not t["changes"]:
        reason = "empty"
    elif seen == {"invalid": "compile"}:
        reason = "syntax"
    elif digest(seen) == digest({"result": TASKS[n]["expected"]}):
        reason = "pass"
    else:
        reason = "error" if "error" in seen else "mismatch"
    return {
        "name": n,
        "status": reason,
        "visible": seen,
        "patch": digest([n, t["diff"]]) if reason == "pass" else None,
    }


def plans(gates, observations):
    return {
        n: choices(
            [g["patch"] for g in gates.values() if g["name"] == n and g["patch"]],
            observations,
        )
        for n in PINS
    }


def select(work, folder):
    rows = inventory(folder)

    def one(t):
        n = t["job"]
        contents = restore(work / "snapshots" / n, t)
        if not contents or t["disallowed_changes"]:
            return gate(t, {}), None
        try:
            for f, content in contents.items():
                compile(content, f, "exec")
        except (ValueError, SyntaxError):
            return gate(t, {"invalid": "compile"}), None
        with patch(work, t) as tree:
            raw = worker(work, tree, n, TASKS[n]["public"])
            seen = {"error": raw["error"].split(":")[0]} if "error" in raw else raw
            g = gate(t, seen)
            return g, (
                {s: measure(work, tree, n, "probe", "candidate", s) for s in SIDES}
                if g["patch"]
                else None
            )

    gates = {}
    observations = {}
    with ThreadPoolExecutor(3) as pool:
        for k, (g, obs) in zip(rows, pool.map(one, rows.values()), strict=True):
            gates[k] = g
            sha = g["patch"]
            if sha:
                require(
                    sha not in observations or digest(observations[sha]) == digest(obs),
                    "unstable probe",
                )
                observations[sha] = obs
    return {
        "attempts": digest(rows),
        "gates": gates,
        "observations": observations,
        "plans": plans(gates, observations),
    }


def receipt(selection):
    return {
        "design": digest(verify()),
        "attempts": selection["attempts"],
        "selection": digest(selection),
        "qualified": sum(bool(g["patch"]) for g in selection["gates"].values()),
    }


def locked(folder):
    rows = inventory(folder)
    selection = read(folder / "selection.json")
    require(
        receipt(selection) == read(ROOT / "receipt.json"), "selection commitment drift"
    )
    require(
        selection["attempts"] == digest(rows) and set(rows) == set(selection["gates"]),
        "attempt drift",
    )
    patches = {}
    for k, t in rows.items():
        g = selection["gates"][k]
        require(digest(g) == digest(gate(t, g["visible"])), "eligibility drift")
        if g["patch"]:
            patches[g["patch"]] = t
    obs = selection["observations"]
    require(
        set(obs) == set(patches)
        and all(
            set(x) == set(SIDES) and all(len(v) == 6 for v in x.values())
            for x in obs.values()
        ),
        "probe inventory",
    )
    require(selection["plans"] == plans(selection["gates"], obs), "plan drift")
    return rows, selection, patches


def audit(work, folder, record):
    _, _, patches = locked(folder)

    def one(row):
        sha, t = row
        n = t["job"]
        with patch(work, t) as tree:
            cases = measure(work, tree, n, "reserved", "candidate")
            tests, _ = lab.tests(work, n, tree)
        actual = {
            "name": n,
            "outcomes": cases,
            "failures": sorted(k for k, v in tests.items() if v == "failed"),
            "events": digest(tests),
        }
        path = folder / "audit" / (sha + ".json")
        if record and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x") as f:
                f.write(
                    json.dumps(
                        actual,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                    + "\n"
                )
        require(digest(actual) == digest(read(path)), "replay drift " + sha)
        return t["id"]

    with ThreadPoolExecutor(3) as pool:
        for i, k in enumerate(pool.map(one, patches.items()), 1):
            print(i, k, flush=True)


def evidence(folder):
    rows, selection, patches = locked(folder)
    controls = read(ROOT / "controls.json")
    tests = read(ROOT / "parents.json")
    observed = {}
    require(
        {p.name for p in (folder / "audit").iterdir()}
        == {sha + ".json" for sha in patches},
        "audit inventory",
    )
    for sha, t in patches.items():
        n = t["job"]
        audit = read(folder / "audit" / (sha + ".json"))
        require(n == audit["name"], "wrong task")
        roster = tests[n]["tests"].copy()
        for k in audit["failures"]:
            require(roster[k] == "passed", "unexpected id")
            roster[k] = "failed"
        require(digest(roster) == audit["events"], "test identity or skip drift")
        expected = controls[n]["reserved"]["expected"]
        misses = [
            i
            for i, (a, b) in enumerate(zip(audit["outcomes"], expected, strict=True))
            if digest(a) != digest(b)
        ]
        observed[sha] = {"name": n, "misses": misses, "failed": audit["failures"]}
    return rows, selection, observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("action", choices=["select", "audit", "replay"])
    args = parser.parse_args()
    work = args.work.resolve()
    sources(work)
    folder = (ROOT if args.action == "replay" else work) / "records"
    if args.action == "select":
        require(not (folder / "audit").exists(), "reserved evidence already open")
        data = select(work, folder)
        store(folder / "selection.json", data)
        store(ROOT / "receipt.json", receipt(data))
        locked(folder)
        print(receipt(data))
    else:
        if args.action == "replay":
            require(
                digest(select(work, folder)) == digest(read(folder / "selection.json")),
                "gate or probe drift",
            )
        audit(work, folder, args.action == "audit")
        evidence(folder)
        print("Complete audit and test inventories verified.")
