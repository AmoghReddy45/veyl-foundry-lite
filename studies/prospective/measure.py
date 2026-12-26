"""Separate pre-draw selection and post-draw audits. Only replay runs submitted code."""

import argparse
import difflib
import json
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from cohort import check, schedule
from decisions import plan
from design import SPECS, ask, domain, indices
from lab import PINS, ROOT, digest, read, require, snapshot_digest, store, tests
from agent import allowed


def inventory(folder):
    check()
    prompts = read(ROOT / "design-lock.json")["prompts"]
    files = {f.name for f in (folder / "attempts").iterdir()}
    require(files == {k + ".json" for k, n in schedule()}, "missing or extra session")
    rows = {}
    for key, name in schedule():
        a = read(folder / "attempts" / (key + ".json"))
        require(
            (a["job"], a["id"], a["prompt"]) == (name, key, prompts[name]),
            "wrong session",
        )
        require(
            a["status"] in ("complete", "timeout", "interrupted") and a["seconds"] > 0,
            "status drift",
        )
        require(
            datetime.fromisoformat(a["started"]) <= datetime.fromisoformat(a["ended"]),
            "clock drift",
        )
        require(
            set(a["tools"]) <= {"command_execution", "file_change"}, "unexpected tools"
        )
        require(
            all(isinstance(v, int) and v >= 0 for v in a["usage"].values()),
            "invalid usage",
        )
        require(
            bool(a["diff"]) == bool(a["changes"]) and a["disallowed_changes"] >= 0,
            "changes drift",
        )
        require(
            all(allowed(PINS[SPECS[name].repo], f) for f in a["changes"]), "unsafe path"
        )
        rows[key] = a
    return rows


def restore(base, entry):
    result = {}
    diff = []
    for filename, edits in sorted(entry["changes"].items()):
        path = base / filename
        require(
            allowed(PINS[SPECS[entry["job"]].repo], filename)
            and path.is_file()
            and not path.is_symlink()
            and path.resolve().is_relative_to(base.resolve()),
            "invalid path",
        )
        old = path.read_text().splitlines(True)
        new = old.copy()
        limit = len(old)
        for start, stop, lines in reversed(edits):
            require(
                0 <= start <= stop <= limit and isinstance(lines, list),
                "bad replacement",
            )
            new[start:stop] = lines
            limit = start
        require(old != new, "no change")
        result[filename] = "".join(new)
        diff.extend(difflib.unified_diff(old, new, "a/" + filename, "b/" + filename))
    require("".join(diff) == entry["diff"], "patch mismatch")
    return result


@contextmanager
def patched(base, sources):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp).resolve() / "repo"
        shutil.copytree(base, path)
        for f, source in sources.items():
            (path / f).write_text(source)
        yield path


def identity(entry):
    return digest([entry["job"], entry["diff"]])


def gate(entry, seen):
    spec = SPECS[entry["job"]]
    if entry["disallowed_changes"]:
        status = "scope"
    elif not entry["changes"]:
        status = "empty"
    elif seen == {"invalid": "compile"}:
        status = "syntax"
    elif digest(seen) == digest({"result": spec.anchor}):
        status = "pass"
    else:
        status = "error" if "error" in seen else "mismatch"
    return {
        "task": entry["job"],
        "status": status,
        "qualified": status == "pass",
        "visible": seen,
        "patch": identity(entry) if status == "pass" else None,
    }


def choices(gates, observations):
    return {
        name: plan(
            name,
            [
                observations[item["patch"]]
                for item in gates.values()
                if item["task"] == name and item["qualified"]
            ],
        )
        for name in SPECS
    }


def select(work, folder):
    entries = inventory(folder)

    def probe(t):
        name = t["job"]
        spec = SPECS[name]
        base = work / "snapshots" / spec.repo
        sources = restore(base, t)
        if t["disallowed_changes"] or not sources:
            return gate(t, {}), None
        try:
            for filename, src in sources.items():
                compile(src, filename, "exec")
        except (SyntaxError, ValueError):
            return gate(t, {"invalid": "compile"}), None
        cases = domain(spec)
        with patched(base, sources) as tree:
            g = gate(t, ask(work, tree, spec, [cases[0]])[0])
            outputs = (
                ask(work, tree, spec, [cases[i] for i in indices(name)])
                if g["qualified"]
                else None
            )
        return g, outputs

    gates = {}
    obs = {}
    with ThreadPoolExecutor(3) as pool:
        for k, (g, outputs) in zip(
            entries, pool.map(probe, entries.values()), strict=True
        ):
            gates[k] = g
            if g["qualified"]:
                key = g["patch"]
                require(
                    key not in obs or digest(obs[key]) == digest(outputs),
                    "non-repeatable probes",
                )
                obs[key] = outputs
    return {
        "sessions": digest(entries),
        "gates": gates,
        "observations": obs,
        "plans": choices(gates, obs),
    }


def receipt(selection):
    return {
        "design": digest(read(ROOT / "design-lock.json")),
        "sessions": selection["sessions"],
        "selection": digest(selection),
        "eligible": sum(t["qualified"] for t in selection["gates"].values()),
        "distinct": len(selection["observations"]),
    }


def verify_selection(folder):
    entries = inventory(folder)
    result = read(folder / "selection.json")
    require(receipt(result) == read(ROOT / "receipt.json"), "pre-draw commitment drift")
    require(
        result["sessions"] == digest(entries) and set(result["gates"]) == set(entries),
        "session drift",
    )
    for k, t in entries.items():
        g = result["gates"][k]
        require(g == gate(t, g["visible"]), "eligibility drift " + k)
    obs = result["observations"]
    expected = {g["patch"] for g in result["gates"].values() if g["qualified"]}
    require(
        set(obs) == expected and all(len(v) == 6 for v in obs.values()),
        "probe inventory",
    )
    require(result["plans"] == choices(result["gates"], obs), "policy drift")
    return entries, result


def remaining(name):
    return sorted(set(range(1, len(domain(SPECS[name])))) - set(indices(name)))


def detail(work, t):
    name = t["job"]
    spec = SPECS[name]
    base = work / "snapshots" / spec.repo
    sources = restore(base, t)
    cases = domain(spec)
    order = remaining(name)
    with patched(base, sources) as tree:
        answers = ask(work, tree, spec, [cases[i] for i in order])
        events, _ = tests(work, spec.repo, tree)
    return {
        "task": name,
        "outcomes": answers,
        "failed": sorted(k for k, v in events.items() if v == "failed"),
        "events": digest(events),
    }


def representative(entries, selection):
    return {
        g["patch"]: entries[k] for k, g in selection["gates"].items() if g["qualified"]
    }


def audit(work, folder, record=False):
    entries, selection = verify_selection(folder)
    unique = representative(entries, selection)

    def one(pair):
        patch, t = pair
        path = folder / "audit" / (patch + ".json")
        actual = detail(work, t)
        if record and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x") as f:
                f.write(
                    json.dumps(
                        actual,
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                        allow_nan=False,
                    )
                    + "\n"
                )
        require(digest(read(path)) == digest(actual), "replay drift " + patch)
        return t["id"]

    with ThreadPoolExecutor(3) as pool:
        for i, key in enumerate(pool.map(one, unique.items()), 1):
            print(i, key, flush=True)
    print("Audited", len(unique), "distinct patches.")


def draw():
    seed = read(ROOT / "draw.json")["receipt_commit"]
    require(bool(re.fullmatch("[0-9a-f]{40}", seed)), "bad seed")
    return {n: indices(n, seed) for n in SPECS}


def evidence(folder):
    entries, selection = verify_selection(folder)
    unique = representative(entries, selection)
    require(
        {f.name for f in (folder / "audit").iterdir()} == {k + ".json" for k in unique},
        "audit inventory",
    )
    controls = read(ROOT / "controls.json")
    rosters = read(ROOT / "parents.json")
    samples = draw()
    results = {}
    for key, t in unique.items():
        name = t["job"]
        raw = read(folder / "audit" / (key + ".json"))
        require(name == raw["task"], "wrong task")
        baseline = rosters[SPECS[name].repo]["tests"].copy()
        require(raw["failed"] == sorted(set(raw["failed"])), "failure list")
        for node in raw["failed"]:
            require(baseline[node] == "passed", "wrong node or skip drift")
            baseline[node] = "failed"
        require(
            digest(baseline) == raw["events"], "test roster or skip drift " + t["id"]
        )
        ids = remaining(name)
        require(len(ids) == len(raw["outcomes"]), "missing outcomes")
        truth = controls[name]["outputs"]
        misses = [
            i
            for i, a in zip(ids, raw["outcomes"], strict=True)
            if digest(a) != digest(truth[i])
        ]
        results[key] = {
            "all_misses": misses,
            "sample_misses": sorted(set(misses) & set(samples[name])),
            "failed": raw["failed"],
        }
    return entries, selection, results


def source_check(work):
    for n, v in read(ROOT / "parents.json").items():
        require(
            snapshot_digest(work / "snapshots" / n) == v["source"],
            "checkout drift " + n,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("action", choices=["select", "audit", "replay"])
    opt = p.parse_args()
    work = opt.work.resolve()
    source_check(work)
    folder = (ROOT if opt.action == "replay" else work) / "records"
    if opt.action == "select":
        require(not (folder / "audit").exists(), "audit already opened")
        selected = select(work, folder)
        store(folder / "selection.json", selected)
        store(ROOT / "receipt.json", receipt(selected))
        verify_selection(folder)
        print(receipt(selected))
    else:
        if opt.action == "replay":
            require(
                digest(select(work, folder)) == digest(read(folder / "selection.json")),
                "visible or probe drift",
            )
        draw()
        audit(work, folder, record=opt.action == "audit")
        evidence(folder)
        print("Verified upstream identities, skips and scenario coverage.")
