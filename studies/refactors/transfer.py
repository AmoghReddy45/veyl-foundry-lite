"""Final within-task diagnostic. Never combine transfer and development counts."""

import argparse
import inspect
from pathlib import Path
from unittest.mock import patch

import challenge
from challenge import (
    PINS,
    ROOT,
    choices,
    coherent,
    compare,
    digest,
    inspect_text,
    locked,
    native,
    panel,
    read,
    require,
    sources,
    store,
    worker,
)
from transfer_cases import REVIEWED, bank


def alias_binding(source, old, new):
    import sqlite3

    def compile_query(src):
        return sqlparse(src, old, new)  # noqa: F821 - bundled with native.sqlparse

    program = compile_query(source)
    # All SQL inputs in this bank begin with SELECT. Force SQLite to resolve
    # the expected outer name, even on a semantically equivalent no-op.
    target = new if old == "__never_seen__" else old
    assert source[:6].lower() == "select"
    try:
        extra = compile_query("select " + target + ".id," + source[6:])
    except sqlite3.OperationalError:
        extra = None
    return program, extra


def language(work, raw=None):
    sources(work)
    facts = {}
    for n, group in bank().items():
        code = inspect.getsource(getattr(native, n)) + "\n"
        fn = n
        if n == "sqlparse":
            code += inspect.getsource(alias_binding) + "\n"
            fn = "alias_binding"
        if raw is None:
            checks = [
                (
                    n,
                    [
                        [*c["args"], c["answer"]]
                        for c in group["probe"] + group["reserved"]
                    ],
                )
            ]
            test = compare
        else:
            checks = []
            for h, row in locked(ROOT / "records")[2].items():
                if row["job"] != n:
                    continue
                data = [
                    [*c["args"], v[1] if type(v) == list and len(v) == 2 else None]
                    for c, v in zip(group["reserved"], raw[h], strict=True)
                ]
                checks.append((h, data))
            test = inspect_text
        code += inspect.getsource(test)
        for key, data in checks:
            program = code + f"\nresult={test.__name__}({fn},{data!r})"
            out = worker(work, work / "snapshots" / n, n, program)
            require("result" in out and len(out["result"]) == len(data), str(out)[:120])
            facts[key] = out["result"]
    return facts


def validate(keys):
    require(set(keys) == set(REVIEWED) == set(bank()) == set(PINS), "roster")
    for n, g in bank().items():
        rows = g["probe"] + g["reserved"]
        require(len(g["probe"]) == 6 and len(rows) == len(keys[n]) == 24, n + " length")
        require(
            all(coherent(c["args"], c["answer"]) for c in rows), n + " invalid plan"
        )
        require(
            all(v[0] is True for v in keys[n]),
            n
            + " bad control "
            + str([i for i, v in enumerate(keys[n]) if v[0] is not True]),
        )

        def norm(c):
            src, old, _ = c["args"]
            escaped = f"\\{ord(old[0]):x} " + old[1:]
            return src.replace("\r", "").replace(escaped, "_esc_").replace(old, "_sym_")

        seen = {
            norm(c)
            for p in (panel()[n], challenge.inputs()[n])
            for c in p["probe"] + p["reserved"]
        }
        require(not seen.intersection(map(norm, rows)), n + " repeated")
        require(len(set(map(norm, rows))) == 12, n + " template overlap")


def design():
    return {
        n: digest((ROOT / n).read_bytes())
        for n in (
            "TRANSFER_PLAN.md",
            "transfer_cases.py",
            "transfer.py",
            "transfer-keys.json",
            "challenge.py",
            "challenge-lock.json",
            "challenge-receipt.json",
            "diagnostic/outcomes.json",
            "native.py",
            "secondary.py",
            "check_keys.py",
            "rules.py",
            "records/manifest.json",
        )
    }


def groups():
    gates = locked(ROOT / "records")[1]["gates"]
    require(
        len(gates) == 30 and len({g["patch"] for g in gates.values()}) == 30, "gates"
    )
    return {
        n: {key: g["patch"] for key, g in gates.items() if g["name"] == n} for n in PINS
    }


def plan(raw):
    decisions = {}
    for n, group in groups().items():
        q = bank()[n]["probe"]
        dev = group[REVIEWED[n]]
        pair = [v for v in group.values() if v != dev]
        require(len(pair) == 2, n)
        missed = [
            i for i, c in enumerate(q) if digest(raw[dev][i]) != digest(c["answer"])
        ]
        decisions[n] = {
            "development": dev,
            "comparison": pair,
            "disagreement": choices(pair, raw),
            "longest": max(range(6), key=lambda i: len(q[i]["args"][0])),
            "development_misses": missed,
        }
    return decisions


def receipt(raw):
    return {
        "lock": digest(design()),
        "inputs": digest(bank()),
        "probes": digest(raw),
        "plan": digest(plan(raw)),
    }


def verify(folder, probes_only=False):
    require(design() == read(ROOT / "transfer-lock.json"), "design")
    validate(read(ROOT / "transfer-keys.json"))
    expected = set(locked(ROOT / "records")[2])

    def checked(name, length):
        v = read(folder / (name + ".json"))
        require(
            set(v) == expected and all(len(x) == length for x in v.values()),
            name + " inventory",
        )
        return v

    probes = checked("probes", 6)
    require(receipt(probes) == read(ROOT / "transfer-receipt.json"), "receipt")
    require(plan(probes) == read(folder / "choices.json"), "choice drift")
    if probes_only:
        return
    outputs = checked("outputs", 18)
    projections = checked("language", 18)
    for n, group in groups().items():
        for h in group.values():
            for c, v, l in zip(
                bank()[n]["reserved"], outputs[h], projections[h], strict=True
            ):
                require(
                    l in ("match", "different", "missing") or l.startswith("raises:"),
                    "label",
                )
                if type(v) == list and len(v) == 2 and v[1] == c["answer"][1]:
                    require(l == "match", "projection conflict")
    return probes, outputs, projections


def run_bank(work, part):
    with patch.object(challenge, "inputs", bank):
        raw = challenge.collect(work, part)
    # Discard the older three-way choice. Compare only the two unread attempts.
    return raw["results"] if part == "probe" else raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["freeze", "choose", "audit", "verify", "replay"]
    )
    parser.add_argument("work", type=Path, nargs="?")
    args = parser.parse_args()
    stage = args.action
    work = args.work.resolve() if args.work else None
    folder = (ROOT if stage in ("verify", "replay") else work) / "transfer"
    if stage == "freeze":
        facts = language(work / "native")
        validate(facts)
        store(ROOT / "transfer-keys.json", facts)
        store(ROOT / "transfer-lock.json", design())
        raise SystemExit
    require(design() == read(ROOT / "transfer-lock.json"), "lock")
    if stage == "replay":
        require(
            language(work / "native") == read(ROOT / "transfer-keys.json"), "controls"
        )
    if stage in ("choose", "replay"):
        out = run_bank(work, "probe")
        if stage == "choose":
            store(folder / "probes.json", out)
            store(folder / "choices.json", plan(out))
            store(ROOT / "transfer-receipt.json", receipt(out))
        require(receipt(out) == read(ROOT / "transfer-receipt.json"), "selection")
    verify(folder, True)
    if stage in ("audit", "replay"):
        out = run_bank(work, "reserved")
        for name, rows in [
            ("outputs", out),
            ("language", language(work / "native", out)),
        ]:
            f = folder / (name + ".json")
            if stage == "audit":
                store(f, rows)
            require(digest(rows) == digest(read(f)), name + " drift")
    if stage != "choose":
        verify(folder)
    print("Transfer check passed", stage)
