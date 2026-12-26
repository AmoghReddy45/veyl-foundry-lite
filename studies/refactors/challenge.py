"""Secondary diagnostic using a new probe bank and reserved bank."""

from evaluate import locked, patch
import argparse
import inspect
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import native
from parents import ROOT, read, require, digest, store, PINS, sources
from collisions import inputs
from corpus import panel
from contracts import imports
from rules import coherent, choices
from bench import exercise, worker
from check_keys import compare
from secondary import inspect_text


def control(work):
    sources(work)
    facts = {}
    for n, group in inputs().items():
        cases = group["probe"] + group["reserved"]
        old = panel()[n]

        def norm(c):
            return c["args"][0].replace("\r", "").replace(c["args"][1], "_sym_")

        prints = {norm(c) for c in old["probe"] + old["reserved"]}
        require(
            len(cases) == 33 and all(coherent(c["args"], c["answer"]) for c in cases),
            "shape",
        )
        data = [[*c["args"], c["answer"]] for c in cases]
        code = (
            inspect.getsource(getattr(native, n))
            + "\n"
            + inspect.getsource(compare)
            + f"\nresult=compare({n},{data!r})"
        )
        out = worker(work, work / "snapshots" / n, n, code)
        require("result" in out, str(out))
        facts[n] = out["result"]
        print(
            n,
            [(j, v[:2]) for j, v in enumerate(facts[n]) if v[0] is not True],
            "overlap",
            [j for j, c in enumerate(cases) if norm(c) in prints],
        )
    return facts


def design():
    return {
        n: digest((ROOT / n).read_bytes())
        for n in (
            "challenge.py",
            "collisions.py",
            "challenge-keys.json",
            "CHALLENGE.md",
            "records/manifest.json",
            "secondary-lock.json",
            "design.json",
        )
    }


def policies(selection, probes):
    return {
        n: choices(
            [g["patch"] for g in selection["gates"].values() if g["name"] == n], probes
        )
        for n in PINS
    }


def collect(work, phase):
    sources(work)
    _, selection, unique = locked(ROOT / "records")
    suite = inputs()

    def one(key):
        row = unique[key]
        n = row["job"]
        data = [v["args"] for v in suite[n][phase]]
        code = (
            imports(n, PINS[n])
            + inspect.getsource(exercise)
            + f"\nresult=exercise({data!r})"
        )
        with patch(work, row) as tree:
            out = worker(work, tree, n, code)
        require("result" in out and len(out["result"]) == len(data), n + " incomplete")
        return out["result"]

    with ThreadPoolExecutor(3) as pool:
        results = dict(zip(unique, pool.map(one, unique), strict=True))
    if phase == "probe":
        return {"results": results, "choices": policies(selection, results)}
    return results


def project(work, raw):
    sources(work)
    unique = locked(ROOT / "records")[2]

    def one(k):
        n = unique[k]["job"]
        args = [
            [*c["args"], r[1] if type(r) == list and len(r) == 2 else None]
            for c, r in zip(inputs()[n]["reserved"], raw[k], strict=True)
        ]
        code = (
            inspect.getsource(getattr(native, n))
            + "\n"
            + inspect.getsource(inspect_text)
            + f"\nresult=inspect_text({n},{args!r})"
        )
        obj = worker(work, work / "snapshots" / n, n, code)
        require("result" in obj and len(obj["result"]) == 27, n)
        return obj["result"]

    with ThreadPoolExecutor(3) as pool:
        return dict(zip(unique, pool.map(one, unique), strict=True))


def seal(trial):
    return {
        "design": digest(design()),
        "inputs": digest(inputs()),
        "selection": digest(trial),
    }


def verify(folder, probes_only=False):
    _, selection, unique = locked(ROOT / "records")
    require(design() == read(ROOT / "challenge-lock.json"), "challenge design drift")
    keys = read(ROOT / "challenge-keys.json")
    for n, g in inputs().items():
        rows = g["probe"] + g["reserved"]
        require(
            len(keys[n]) == len(rows) == 33 and all(v[0] is True for v in keys[n]),
            "invalid keys",
        )
        require(all(coherent(c["args"], c["answer"]) for c in rows), "plan mismatch")
        require(
            max(range(6), key=lambda i: len(rows[i]["args"][0])) == 5,
            "unexpected longest",
        )

        def norm(c):
            return c["args"][0].replace("\r", "").replace(c["args"][1], "_sym_")

        old = panel()[n]
        require(
            not set(map(norm, old["probe"] + old["reserved"])).intersection(
                map(norm, rows)
            ),
            "primary overlap",
        )
        require(
            not set(map(norm, g["probe"])).intersection(map(norm, g["reserved"])),
            "reserved overlap",
        )
    trial = read(folder / "questions.json")
    require(
        seal(trial) == read(ROOT / "challenge-receipt.json"), "challenge receipt drift"
    )
    probes = trial["results"]
    require(
        set(probes) == set(unique) and all(len(v) == 6 for v in probes.values()),
        "question coverage",
    )
    require(trial["choices"] == policies(selection, probes), "choice drift")
    if probes_only:
        return
    audits = read(folder / "outcomes.json")
    extra = read(folder / "projections.json")
    require(
        set(audits) == set(extra) == set(unique)
        and all(len(audits[h]) == len(extra[h]) == 27 for h in unique),
        "audit coverage",
    )
    return selection, trial, audits, extra


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["freeze", "choose", "audit", "replay", "verify"]
    )
    parser.add_argument("work", type=Path, nargs="?")
    args = parser.parse_args()
    work = args.work.resolve() if args.work else None
    stage = args.action
    folder = (ROOT if stage in ("verify", "replay") else work) / "diagnostic"
    if stage == "freeze":
        facts = control(work / "native")
        require(
            all(
                len(v) == 33 and all(row[0] is True for row in v)
                for v in facts.values()
            ),
            "control",
        )
        store(ROOT / "challenge-keys.json", facts)
        store(ROOT / "challenge-lock.json", design())
        raise SystemExit
    require(design() == read(ROOT / "challenge-lock.json"), "design drift")
    if stage == "replay":
        require(
            control(work / "native") == read(ROOT / "challenge-keys.json"),
            "control drift",
        )
    if stage in ("choose", "replay"):
        out = collect(work, "probe")
        if stage == "choose":
            store(folder / "questions.json", out)
            store(ROOT / "challenge-receipt.json", seal(out))
        require(
            digest(out) == digest(read(folder / "questions.json")),
            "probe repeatability",
        )
    verify(folder, True)
    if stage in ("audit", "replay"):
        outputs = collect(work, "reserved")
        facts = project(work / "native", outputs)
        for f, data in [("outcomes.json", outputs), ("projections.json", facts)]:
            if stage == "audit":
                store(folder / f, data)
            require(digest(data) == digest(read(folder / f)), f + " drift")
    if stage != "choose":
        verify(folder)
    print("Verified challenge", stage)
