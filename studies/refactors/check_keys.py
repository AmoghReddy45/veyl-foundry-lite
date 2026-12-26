"""Audit the interpretation of marked sites on the clean parent only."""

import argparse
import inspect
from pathlib import Path

import native
from parents import ROOT, PINS, require, read, digest, store, sources
from bench import worker
from corpus import panel


def compare(check, examples):
    verdicts = []
    for source, old, new, (edits, answer) in examples:
        try:
            left = check(source, old, new)
            right = check(answer, "__never_seen__", new)
            original = check(source, "__never_seen__", new)
            dropped = []
            for skip in range(len(edits)):
                trial = source
                for idx in reversed(range(len(edits))):
                    i, j, s = edits[idx]
                    if idx != skip:
                        trial = trial[:i] + s + trial[j:]
                try:
                    dropped.append(
                        "different"
                        if check(trial, "__never_seen__", new) != right
                        else "same"
                    )
                except Exception as exc:
                    dropped.append("raises:" + type(exc).__name__)
            verdicts.append([left == right, original != right, dropped])
        except Exception as exc:
            verdicts.append([type(exc).__name__, str(exc)[:96]])
    return verdicts


def collect(work):
    sources(work)
    results = {}
    for n, group in panel().items():
        data = [
            [*c["args"], c["answer"]] for k in ("probe", "reserved") for c in group[k]
        ]
        program = (
            inspect.getsource(getattr(native, n))
            + "\n"
            + inspect.getsource(compare)
            + f"\nresult=compare({n},{data!r})"
        )
        out = worker(work, work / "snapshots" / n, n, program)
        require("result" in out, str(out)[:190])
        results[n] = out["result"]
        print(
            n,
            [(i, v) for i, v in enumerate(results[n]) if v[0] is not True],
            flush=True,
        )
    return results


def verify():
    facts = read(ROOT / "native.json")
    require(set(facts) == set(PINS), "native roster")
    for n, values in facts.items():
        require(
            len(values) == 32 and all(v[0] is True for v in values),
            "native mismatch " + n,
        )
        examples = panel()[n]["probe"] + panel()[n]["reserved"]
        require(
            all(
                len(row[2]) == len(ex["answer"][0])
                for row, ex in zip(values, examples, strict=True)
            ),
            "omission coverage",
        )
    from collections import Counter

    print(
        Counter(
            t.split(":")[0]
            for group in facts.values()
            for _, _, values in group
            for t in values
        )
    )
    signal = sum(b for group in facts.values() for _, b, _ in group)
    print(
        signal,
        "out of",
        sum(map(len, facts.values())),
        "projections distinguish unchanged input from the answer.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    if args.work:
        facts = collect(args.work.resolve())
        if args.record:
            store(ROOT / "native.json", facts)
        require(digest(facts) == digest(read(ROOT / "native.json")), "native drift")
    verify()
