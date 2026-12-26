"""Check an explicit API requirement without using upstream answers or the question pool."""

import argparse
from pathlib import Path

from agent_audit import attempts, restore
from evaluate import ARMS, expand, load_run, qualifying
from jobs import jobs
from patching import HERE, amend, digest, read, store
from runtime import checkout, run
from study import require

JOB = jobs["rich"]
CHECK = """
from inspect import signature
from rich.cells import chop_cells
sig=signature(chop_cells)
result = {"names":list(sig.parameters)}
for label,kwargs in [("width",{"width":3}),("legacy",{"max_size":3}),("position",{"position":1,"width":3})]:
    try:
        sig.bind("A界B",**kwargs)
        result[label]=True
    except TypeError:
        result[label]=False

result["positional"]=chop_cells("A界B",3)
try:
    result["keyword"]=chop_cells("A界B",width=3)
except TypeError:
    result["keyword"]="TypeError"
"""

# A takes one cell, 界 takes two and B takes one. The first two fit exactly.
EXPECTED = {
    "names": ["text", "width"],
    "width": True,
    "legacy": False,
    "position": False,
    "positional": ["A界", "B"],
    "keyword": ["A界", "B"],
}


def measure(work):
    tree = work / "trees" / "rich"
    rows, _, audits, _ = load_run(HERE / "records")
    keys = qualifying(rows, "extended")
    ids = {k: v for k, v in keys.items() if rows[k]["job"] == "rich"}
    sources = {
        "parent": {},
        "target": {f: (tree / "target" / f).read_text() for f in JOB["files"]},
    }
    for k, v in ids.items():
        require(not audits[v]["failed"], "expected upstream pass")
        row = rows[k]
        turn = row["arms"]["extended"][-1]
        stream = row["streams"][turn["stream"]]
        files, diff = amend(tree / "parent", JOB, expand(stream, 2048))
        require(digest(["rich", diff]) == v, "diff drift")
        sources[k] = files
    for arm in ARMS:
        require(
            all(qualifying(rows, arm)[k] == v for k, v in ids.items()),
            "different Rich edits",
        )
    for k, t in attempts(HERE / "agents").items():
        if t["job"] == "rich":
            sources[k] = restore(tree / "parent", t)
    outcomes = {}
    for name, files in sources.items():
        with checkout(work, "rich", files) as path:
            observation = run(JOB, path, work / "venv/bin/python", probe=CHECK)
        require("result" in observation, "probe failed to run")
        outcomes[name] = observation["result"]
    return {"outcomes": outcomes, "check": digest(CHECK), "expected": EXPECTED}


def verify(data):
    require(
        data["check"] == digest(CHECK) and data["expected"] == EXPECTED, "check drift"
    )
    observed = data["outcomes"]
    require(
        len(observed) == 13
        and observed["parent"] != EXPECTED
        and observed["target"] == EXPECTED,
        "bad controls",
    )
    failed = [k for k, v in observed.items() if v != EXPECTED and k != "parent"]
    print("Public contract mismatches", failed)
    return failed


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    path = HERE / "rich_diagnostic.json"
    if args.work:
        result = measure(args.work.resolve())
        verify(result)
        if args.record:
            store(path, result)
        require(result == read(path), "signature replay drift")
    verify(read(path))
