"""Secondary equal-valued replacement diagnostic, isolated from primary decisions."""

import argparse
import inspect
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from parents import PINS, ROOT, digest, read, store, require, sources
from evaluate_history import locked, patch
from bench import worker
from episodes import reference
import fixtures


def experiment(build, mode):
    x, package, handle, append, replace, other, view, report, checkpoint = build("base")
    if mode == "submitted":
        history = package.edit_history(x, limit=2)
    else:
        history = reference(checkpoint, x, 2, "reference")
    old = handle()
    initial = view(old)
    with history.edit():
        replace("base")
    new = handle()
    entry = [old is not new, initial == view(new)]

    def observe(expected):
        live = handle()
        return [view(live) == initial, view(expected) == initial, live is expected]

    undo = history.undo()
    if mode == "substitute":
        replace("base")
    before = observe(old)

    class Cancel(Exception):
        pass

    try:
        with history.edit():
            append(handle(), "temporary")
            replace("base")
            raise Cancel
    except Cancel:
        pass
    if mode == "substitute":
        replace("base")
    aborted = observe(old)
    redo = history.redo()
    if mode == "substitute":
        replace("base")
    after = observe(new)
    return {
        "entry": entry,
        "traversal": [undo, redo],
        "undo": before,
        "abort": aborted,
        "redo": after,
    }


def probe(work, tree, name, mode):
    code = inspect.getsource(getattr(fixtures, name))
    if mode == "submitted":
        code = (
            code[: code.index("    def checkpoint(")]
            + "    checkpoint=None\n"
            + code[code.rindex("    return x,") :]
        )
    else:
        code += "\n" + inspect.getsource(reference)
    code += (
        "\n" + inspect.getsource(experiment) + f"\nresult=experiment({name},{mode!r})"
    )
    answer = worker(work, tree, name, code)
    return {"error": answer["error"].split(":")[0]} if "error" in answer else answer


def expected(substitute):
    return {
        "result": {
            "entry": [True, True],
            "traversal": [True, True],
            **{k: [True, True, not substitute] for k in ("undo", "abort", "redo")},
        }
    }


def controls(work):
    out = {}
    for name in PINS:
        out[name] = {}
        for mode in ("reference", "substitute"):
            actual = probe(work, work / "snapshots" / name, name, mode)
            require(
                digest(actual) == digest(expected(mode == "substitute")),
                str((name, mode, actual)),
            )
            out[name][mode] = actual
    return out


def commitment(facts):
    return {
        "design": read(ROOT / "commitment.json")["design"],
        "identity_panel": digest((ROOT / "identity_panel.py").read_bytes()),
        "controls": digest(facts),
    }


def run_all(work, folder):
    _, _, unique = locked(folder)

    def one(t):
        with patch(work, t) as tree:
            return probe(work, tree, t["job"], "submitted")

    with ThreadPoolExecutor(3) as pool:
        return dict(zip(unique, pool.map(one, unique.values()), strict=True))


def verify(folder):
    facts = read(ROOT / "identity-controls.json")
    require(
        commitment(facts) == read(ROOT / "identity-commitment.json"),
        "secondary panel drift",
    )
    require(set(facts) == set(PINS), "incomplete secondary controls")
    for cases in facts.values():
        for mode in ("reference", "substitute"):
            require(
                digest(cases[mode]) == digest(expected(mode == "substitute")),
                "bad secondary control",
            )
    _, selection, unique = locked(folder)
    results = read(folder / "identity.json")
    require(set(results) == set(unique), "secondary submission inventory")
    return {
        k: results[g["patch"]]
        for k, g in selection["gates"].items()
        if g["patch"] and digest(results[g["patch"]]) != digest(expected(False))
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    p.add_argument("--controls", action="store_true")
    a = p.parse_args()
    folder = ROOT / "records"
    if a.work:
        work = a.work.resolve()
        sources(work)
        facts = controls(work)
        if a.controls and a.record:
            store(ROOT / "identity-controls.json", facts)
            store(ROOT / "identity-commitment.json", commitment(facts))
        require(
            digest(facts) == digest(read(ROOT / "identity-controls.json")),
            "secondary control drift",
        )
        print("Verified all 20 equal-value controls.")
        if not a.controls:
            if a.record:
                folder = work / "records"
            data = run_all(work, folder)
            if a.record:
                store(folder / "identity.json", data)
            require(
                digest(data) == digest(read(folder / "identity.json")),
                "identity replay drift",
            )
    if not a.controls:
        print("Identity panel deviations", verify(folder))
