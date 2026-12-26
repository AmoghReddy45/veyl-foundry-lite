"""Calibrate the frozen tests on controlled changes to the generated code."""

import argparse
import copy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from parents import ROOT, PINS, digest, read, require, sources, store
from run_trial import TASKS
from evaluate_history import locked, patch
from bench import measure, worker
from identity_panel import probe as identity, expected as ideal
from roundtrip import exercise, expand
from episodes import panel

# The last transformation weakens the same policy in either a common method
# or both public methods. Operate on submitted lines only, never parent code.
FAULTS = {
    "exception": ("except BaseException:", "except Exception:"),
    "nested": ("if self._depth == 1:", "if self._depth >= 1:"),
    "capacity": ("maxlen=limit", "maxlen=(limit + 1)"),
    "branch": ("self._redo.clear()", "pass"),
    "zero": ("limit <= 0", "limit < 0"),
    "busy": ("if self._depth:", "if self._depth > 1:"),
}


def mutate(row, fault):
    before, after = FAULTS[fault]
    changed = copy.deepcopy(row)
    sites = []
    for f, edits in changed["changes"].items():
        for i, (_, _, lines) in enumerate(edits):
            for j, line in enumerate(lines):
                if before in line:
                    require(
                        line.count(before) == 1 and ("+" + line) in row["diff"],
                        "missing line",
                    )
                    require(
                        row["diff"].count("+" + line)
                        in ([1, 2] if fault == "busy" else [1]),
                        "ambiguous line",
                    )
                    sites.append([f, i, j])
                    alt = line.replace(before, after)
                    lines[j] = alt
                    changed["diff"] = changed["diff"].replace("+" + line, "+" + alt, 1)
    require(len(sites) in ([1, 2] if fault == "busy" else [1]), "ambiguous mutation")
    require(
        sum(
            1 for s in changed["diff"].splitlines() if s.startswith("+") and before in s
        )
        == 0,
        "unchanged site",
    )
    return changed, {"edits": sites, "diff": digest(changed["diff"].encode())}


def reduced(outputs, expected):
    require(len(outputs) == len(expected), "incomplete phase")
    misses = {
        i: v
        for i, (v, e) in enumerate(zip(outputs, expected, strict=True))
        if digest(v) != digest(e)
    }
    return {
        "hash": digest(outputs),
        "misses": list(misses),
        "first": next(iter(misses.values()), None),
    }


def collect(work, unique):
    base = read(ROOT / "controls.json")
    clients = read(ROOT / "client-parents.json")
    jobs = [(sha, f) for f in FAULTS for sha in unique]

    def one(job):
        sha, f = job
        raw = unique[sha]
        n = raw["job"]
        t, info = mutate(raw, f)
        with patch(work, t) as tree:
            for path in t["changes"]:
                compile((tree / path).read_text(), path, "exec")
            visible = worker(work, tree, n, TASKS[n]["public"])
            probe = [{"value": q["fresh"]} for q in base[n]["probe"]["expected"]]
            measures = {
                side: reduced(measure(work, tree, n, "probe", "candidate", side), probe)
                for side in ("fresh", "retained")
            }
            audit = reduced(
                measure(work, tree, n, "reserved", "candidate"),
                base[n]["reserved"]["expected"],
            )
            equal = identity(work, tree, n, "submitted")
            client = exercise(work, tree, n, "history")
        return {
            **info,
            "visible": visible,
            **measures,
            "identity": reduced([equal], [ideal(False)]),
            "client": reduced([client], [expand(clients[n])]),
            "reserved": audit,
        }

    data = {k: {} for k in unique}
    with ThreadPoolExecutor(4) as pool:
        for i, ((k, f), info) in enumerate(
            zip(jobs, pool.map(one, jobs), strict=True), 1
        ):
            data[k][f] = info
            if i % 10 == 0:
                print(i, f, flush=True)
    return data


def validate(data, unique):
    require(set(data) == set(unique), "mutation coverage")
    controls = read(ROOT / "controls.json")
    fingerprints = set()
    for k, t in unique.items():
        n = t["job"]
        require(set(data[k]) == set(FAULTS), "mutation inventory")
        expected = controls[n]
        for f, item in data[k].items():
            _, info = mutate(t, f)
            require(all(item[s] == v for s, v in info.items()), "mutation diff")
            fingerprints.add(item["diff"])
            require(
                digest(item["visible"]) == digest({"result": TASKS[n]["expected"]}),
                "visible deviation",
            )
            for key, count in [
                ("reserved", len(panel()["reserved"])),
                ("identity", 1),
                ("client", 1),
                ("fresh", 6),
                ("retained", 6),
            ]:
                metrics = item[key]
                indices = metrics["misses"]
                require(
                    indices == sorted(set(indices))
                    and all(0 <= i < count for i in indices),
                    "invalid index",
                )
                require(
                    bool(indices) == (metrics["first"] is not None), "missing witness"
                )
                if key in ("reserved", "fresh", "retained"):
                    answers = (
                        expected["reserved"]["expected"]
                        if key == "reserved"
                        else [{"value": r[key]} for r in expected["probe"]["expected"]]
                    )
                    if indices:
                        require(
                            digest(answers[indices[0]]) != digest(metrics["first"]),
                            "equal witness",
                        )
                    else:
                        require(metrics["hash"] == digest(answers), "match digest")
    require(len(fingerprints) == len(unique) * len(FAULTS), "duplicate mutants")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    unique = locked(ROOT / "records")[2]
    path = ROOT / "calibration.json"
    if args.work:
        w = args.work.resolve()
        sources(w)
        data = collect(w, unique)
        if args.record:
            store(path, data)
        require(digest(data) == digest(read(path)), "mutation replay drift")
    validate(read(path), unique)
    print(
        "Verified",
        len(unique) * len(FAULTS),
        "separate mutations on",
        len(unique),
        "patches.",
    )
