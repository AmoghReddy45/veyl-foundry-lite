"""Exploratory client behavior, frozen after learning the primary result."""

import argparse
import inspect
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import clients
from bench import worker
from evaluate_history import locked, patch
from parents import PINS, ROOT, digest, read, require, sources, store


def trip(make, mode):
    import json

    class Stop(BaseException):
        pass

    target, change, view = make()
    history = None
    row = {}

    def observe(k):
        row[k] = json.loads(json.dumps(view(), allow_nan=False))

    observe("start")
    if mode == "plain":
        change()
        observe("commit")
        return row
    try:
        history = target.edit_history(limit=2)
        with history.edit():
            change()
        observe("commit")
        row["undo_ok"] = history.undo()
        observe("undo")
        cancel = Stop()
        try:
            with history.edit():
                change()
                raise cancel
        except Stop as exc:
            row["propagated"] = exc is cancel
        observe("abort")
        row["redo_ok"] = history.redo()
        observe("redo")
    except BaseException as exc:
        row["exception"] = type(exc).__name__
    return row


def exercise(work, tree, name, mode):
    program = "\n".join(
        [
            inspect.getsource(getattr(clients, name)),
            inspect.getsource(trip),
            f"result=trip({name},{mode!r})",
        ]
    )
    out = worker(work, tree, name, program)
    require("result" in out, "client error " + name + " " + str(out)[:220])
    return out["result"]


def expand(row):
    a, b = row["start"], row["commit"]
    return {
        "start": a,
        "commit": b,
        "undo_ok": True,
        "undo": a,
        "propagated": True,
        "abort": a,
        "redo_ok": True,
        "redo": b,
    }


def expected(work):
    out = {}
    for name in PINS:
        tree = work / "snapshots" / name
        a = exercise(work, tree, name, "plain")
        b = exercise(work, tree, name, "plain")
        require(
            digest(a) == digest(b) and digest(a["start"]) != digest(a["commit"]),
            "unstable or vacuous " + name,
        )
        out[name] = a
    return out


def inputs():
    return {
        n: digest((ROOT / n).read_bytes())
        for n in [
            "roundtrip.py",
            "clients.py",
            "client-parents.json",
            "receipt.json",
            "records/manifest.json",
        ]
    }


def collect(work, unique):
    def one(t):
        with patch(work, t) as tree:
            return {
                mode: exercise(work, tree, t["job"], mode)
                for mode in ["plain", "history"]
            }

    with ThreadPoolExecutor(3) as pool:
        return dict(zip(unique, pool.map(one, unique.values()), strict=True))


def differences(target, actual):
    if digest(target) == digest(actual):
        return []
    keys = []
    for k, val in target.items():
        if (
            k not in actual
            or not isinstance(val, dict)
            or not isinstance(actual[k], dict)
        ):
            if k not in actual or digest(val) != digest(actual[k]):
                keys.append(k)
        else:
            keys.extend(k + "." + s for s in differences(val, actual[k]))
    keys.extend(sorted(set(actual) - set(target)))
    return keys


def verify():
    require(inputs() == read(ROOT / "client-lock.json"), "client commitment drift")
    base = read(ROOT / "client-parents.json")
    require(set(base) == set(PINS), "client roster")
    _, selection, unique = locked(ROOT / "records")
    data = read(ROOT / "client-observations.json")
    require(set(data) == set(unique), "client coverage")
    result = {}
    for case, g in selection["gates"].items():
        if g["patch"]:
            row = data[g["patch"]]
            initial = base[g["name"]]
            require(set(row) == {"plain", "history"}, "incomplete client")
            require(
                digest(initial) == digest(row["plain"]), "plain behavior drift " + case
            )
            result[case] = differences(expand(initial), row["history"])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--record", action="store_true")
    a = p.parse_args()
    if a.work:
        work = a.work.resolve()
        sources(work)
        parent = expected(work)
        if a.freeze:
            store(ROOT / "client-parents.json", parent)
            store(ROOT / "client-lock.json", inputs())
            print("Frozen", inputs())
            raise SystemExit
        require(
            digest(parent) == digest(read(ROOT / "client-parents.json")), "parent drift"
        )
        require(inputs() == read(ROOT / "client-lock.json"), "input drift")
        data = collect(work, locked(ROOT / "records")[2])
        if a.record:
            store(ROOT / "client-observations.json", data)
        require(
            digest(data) == digest(read(ROOT / "client-observations.json")),
            "round-trip replay drift",
        )
    verdicts = verify()
    print(
        len(verdicts),
        "clients checked. Exploratory deviations",
        {k: v for k, v in verdicts.items() if v},
    )
