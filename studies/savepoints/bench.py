"""Run the differential controls and exercise programs on restricted workers."""

import argparse
import inspect
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from parents import ROOT, PINS, read, require, run, store, digest, sources
import episodes as ep
import fixtures
from requests_panel import jobs


def program(name, phase, mode, observer=None):
    text = inspect.getsource(getattr(fixtures, name))
    if mode in {"candidate", "erase"}:
        text = (
            text[: text.index("    def checkpoint(")]
            + "    checkpoint=None\n"
            + text[text.rindex("    return x,") :]
        )
    else:
        text += "\n" + inspect.getsource(ep.reference)
    cases = ep.panel()[phase]
    if mode == "erase":
        cases = [(*case, ep.compile_log(case[0], case[1])) for case in cases]
    if phase == "probe" and mode == "candidate":
        require(observer in ("fresh", "retained"), "missing observer")
    return "\n".join(
        [
            text,
            inspect.getsource(ep.run_one),
            inspect.getsource(ep.execute),
            f"result=execute({name},{cases!r},{phase!r},{mode!r},{observer!r})",
        ]
    )


def worker(work, tree, name, program):
    return run(PINS[name], tree, work / "venv/bin/python", probe=program)


def measure(work, tree, name, phase, mode, observer=None):
    result = worker(work, tree, name, program(name, phase, mode, observer))
    require("result" in result, "worker incomplete " + name + " " + str(result)[:240])
    rows = result["result"]
    require(len(rows) == len(ep.panel()[phase]), "incomplete measurement")
    return rows


def control(work, name):
    tree = work / "snapshots" / name
    j = jobs(PINS)[name]
    parent = worker(work, tree, name, j["public"])
    require(
        parent.get("error", "").startswith("AttributeError:"),
        "unexpected parent " + name + " " + str(parent),
    )
    facts = {"parent": parent["error"].split(":")[0]}
    for phase in ep.panel():
        expected = measure(work, tree, name, phase, "erase")
        matched = measure(work, tree, name, phase, "reference")
        for i, (a, b) in enumerate(zip(expected, matched, strict=True)):
            require(
                "error" not in a and digest(a) == digest(b),
                f"{name} {phase} {ep.panel()[phase][i]} {a} vs {b}",
            )
        rows = {"expected": expected}
        for mode in ("leaky", "skip_undo"):
            outputs = measure(work, tree, name, phase, mode)
            bad = [
                i
                for i, (a, b) in enumerate(zip(outputs, expected, strict=True))
                if digest(a) != digest(b)
            ]
            require(bad, "vacuous control " + mode + " " + name)
            rows[mode] = bad
        facts[phase] = rows
    print(
        name, *(len(facts["reserved"][k]) for k in ("leaky", "skip_undo")), flush=True
    )
    return facts


def controls(work):
    sources(work)

    def one(name):
        try:
            return control(work, name)
        except Exception as e:
            print(str(e)[:850], flush=True)

    with ThreadPoolExecutor(3) as pool:
        facts = dict(zip(PINS, pool.map(one, PINS), strict=True))
    require(all(facts.values()), "incomplete controls")
    return facts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    observed = controls(args.work.resolve())
    path = ROOT / "controls.json"
    if args.record:
        store(path, observed)
    require(digest(observed) == digest(read(path)), "control drift")
