"""Optional reference length check with the frozen Qwen tokenizer (no weights)."""

import argparse
from pathlib import Path

from feasibility import project
from jobs import jobs
from patching import HERE, digest, read, store
from study import require


def lengths(work, path):
    from tokenizers import Tokenizer

    info = read(HERE / "records/model.json")
    require(
        digest(path.read_bytes()) == info["sha256"]["tokenizer.json"], "wrong tokenizer"
    )
    tokenizer = Tokenizer.from_file(str(path))
    counts = {}
    for name, job in jobs.items():
        text, _ = project(work / "trees" / name, job)
        require(
            digest(text) == read(HERE / "feasibility.json")[name]["edits"],
            "unexpected edit",
        )
        counts[name] = len(tokenizer.encode(text, add_special_tokens=False).ids)
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("tokenizer", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    data = lengths(args.work, args.tokenizer)
    report = HERE / "sizing.json"
    if args.record:
        store(report, data)
    require(data == read(report), "reference lengths changed")
    print(data)
