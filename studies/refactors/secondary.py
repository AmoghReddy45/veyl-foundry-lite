"""Check the submitted text as data against an alternate language projection."""

from evaluate import locked

import argparse
import inspect
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import native
from bench import worker
from check_keys import verify as verify_keys
from corpus import panel
from parents import ROOT, read, digest, require, store, sources


def inspect_text(check, cases):
    labels = []
    for source, old, new, text in cases:
        expected = check(source, old, new)
        if type(text) != str:
            labels.append("missing")
            continue
        try:
            actual = check(text, "__never_seen__", new)
            labels.append("match" if expected == actual else "different")
        except Exception as e:
            labels.append("raises:" + type(e).__name__)
    return labels


def inputs():
    files = (
        "native.py",
        "native.json",
        "secondary.py",
        "check_keys.py",
        "requirements-native.txt",
        "SUPPLEMENT.md",
        "commitment.json",
    )
    return {f: digest((ROOT / f).read_bytes()) for f in files}


def collect(work, folder):
    sources(work)
    unique = locked(folder)[2]

    def one(k):
        n = unique[k]["job"]
        outputs = read(folder / "audit" / (k + ".json"))["outcomes"]
        data = [
            [*c["args"], v[1] if isinstance(v, list) and len(v) == 2 else None]
            for c, v in zip(panel()[n]["reserved"], outputs, strict=True)
        ]
        code = (
            inspect.getsource(getattr(native, n))
            + "\n"
            + inspect.getsource(inspect_text)
            + f"\nresult=inspect_text({n},{data!r})"
        )
        out = worker(work, work / "snapshots" / n, n, code)
        require("result" in out, str(out)[:200])
        return out["result"]

    with ThreadPoolExecutor(3) as pool:
        return dict(zip(unique, pool.map(one, unique), strict=True))


def validate(folder):
    require(inputs() == read(ROOT / "secondary-lock.json"), "supplement drift")
    data = read(folder / "secondary.json")
    keys = locked(folder)[2]
    require(set(data) == set(keys), "secondary inventory")
    for k, row in data.items():
        n = keys[k]["job"]
        raw = read(folder / "audit" / (k + ".json"))["outcomes"]
        require(len(row) == 26, "secondary length")
        for item, case, verdict in zip(raw, panel()[n]["reserved"], row, strict=True):
            require(
                verdict in ("match", "missing", "different")
                or verdict.startswith("raises:"),
                "bad label",
            )
            if (
                isinstance(item, list)
                and len(item) == 2
                and item[1] == case["answer"][1]
            ):
                require(verdict == "match", "expected text projection drift")
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path)
    p.add_argument("--record", type=Path)
    p.add_argument("--freeze", action="store_true")
    args = p.parse_args()
    verify_keys()
    if args.freeze:
        store(ROOT / "secondary-lock.json", inputs())
        raise SystemExit
    folder = args.record or ROOT / "records"
    if args.work:
        out = collect(args.work.resolve(), folder)
        if args.record:
            store(folder / "secondary.json", out)
        require(out == read(folder / "secondary.json"), "projection drift")
    print(len(validate(folder)), "secondary records verified.")
