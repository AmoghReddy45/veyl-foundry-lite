"""Post-hoc sensitivity to positional calls into two private attrs helpers."""

import argparse
import ast
from pathlib import Path

from agent_audit import restore
from jobs import jobs
from patching import HERE, digest, read, store
from runtime import checkout, run
from study import require, roster, suite

SOURCE = "src/attr/_make.py"
TEST = "tests/test_make.py"
NAMES = ("_ClassBuilder", "_transform_attrs")
JOB = jobs["attrs"]
MATRIX = """
import attr, attrs, inspect
from itertools import product

def example(api, base_kw, child_kw, force, parent_field, local_field):
    if api=="attrs":
        make = attrs.define
        factory = attrs.field
    else:
        make = attr.s
        factory = attr.ib
    opts = {"auto_attribs": True, "slots": False}
    @make(kw_only=base_kw, **opts)
    class Base:
        parent: int
        if parent_field!="auto":
            parent = factory(kw_only=parent_field)
    if force!="default":
        opts["force_kw_only"]=force
    @make(kw_only=child_kw, **opts)
    class Child(Base):
        local: int
        if local_field=="default":
            local = factory()
        elif local_field!="auto":
            local = factory(kw_only=local_field)
    c=Child(parent=11,local=22)
    return [[(p.name, p.kind.name) for p in inspect.signature(cls).parameters.values()] for cls in (Base, Child)] + [
        [(f.name,f.kw_only) for f in attrs.fields(Child)],
        list(Child.__match_args__), attrs.asdict(c), attrs.asdict(attrs.evolve(c,local=33))]

result=[]
for case in product(["attr","attrs"],[False,True],[False,True],["default",False,True],
                    ["auto",False,True],["auto","default",None,False,True]):
    try:
        result.append([case,example(*case)])
    except Exception as exc:
        result.append([case,{"error":type(exc).__name__}])
"""


def parameters(code):
    functions = {}
    for node in ast.parse(code).body:
        if isinstance(node, ast.ClassDef) and node.name == "_ClassBuilder":
            init = next(
                f
                for f in node.body
                if isinstance(f, ast.FunctionDef) and f.name == "__init__"
            )
            functions[node.name] = [x.arg for x in init.args.args[1:]]
        if isinstance(node, ast.FunctionDef) and node.name == "_transform_attrs":
            functions[node.name] = [x.arg for x in node.args.args]
    require(set(functions) == set(NAMES), "missing helper")
    return functions


def named_calls(test, reference):
    """Insert only name= at existing argument positions. Preserve all other bytes."""
    names = parameters(reference)
    lines = test.splitlines(keepends=True)
    inserts = []
    calls = []
    for node in ast.walk(ast.parse(test)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        name = node.func.id
        if name not in NAMES or len(node.args) <= 1:
            continue
        require(
            len(node.args) == len(names[name]) and not node.keywords,
            "unexpected helper call",
        )
        calls.append([name, node.lineno])
        for param, arg in zip(names[name], node.args, strict=True):
            inserts.append((arg.lineno - 1, arg.col_offset, param))
    for line, col, param in sorted(inserts, reverse=True):
        raw = lines[line].encode()
        lines[line] = (raw[:col] + param.encode() + b"=" + raw[col:]).decode()
    changed = "".join(lines)
    ast.parse(changed)
    return changed, sorted(calls)


def measure(work):
    tree = work / "trees" / "attrs"
    controls = read(HERE / "controls.json")["attrs"]
    reference = {f: (tree / "target" / f).read_text() for f in JOB["files"]}
    original = (tree / "target" / TEST).read_text()
    test, calls = named_calls(original, reference[SOURCE])
    candidates = {"target": reference, "parent": {}}
    audits = read(HERE / "agents/audit.json")["suites"]
    prior = {n: v["suite"] for n, v in controls.items() if n in ("target", "parent")}
    for i in range(1, 4):
        name = f"attrs-{i}"
        t = read(HERE / "agents/attempts" / (name + ".json"))
        candidates[name] = restore(tree / "parent", t)
        prior[name] = audits[digest(["attrs", t["diff"]])]
    findings = {}
    key = None
    for name, files in candidates.items():
        with checkout(work, "attrs", files, audit=True) as path:
            (path / TEST).write_text(test)
            changed = suite(JOB, path, work)
            require(roster(changed) == roster(prior[name]), "roster drift")
        with checkout(work, "attrs", files) as path:
            output = run(JOB, path, work / "venv/bin/python", probe=MATRIX)
        require("result" in output and len(output["result"]) == 360, "grid failure")
        values = output["result"]
        if name == "target":
            key = values
            require(
                not changed["failed"]
                and all(isinstance(v, list) for case, v in values),
                "broken reference",
            )
        diffs = []
        for (inputs, expected), (observed, actual) in zip(key, values, strict=True):
            require(observed == inputs, "grid inputs")
            if digest(expected) != digest(actual):
                diffs.append(inputs)
        findings[name] = {
            "original": prior[name]["failed"],
            "with_names": changed["failed"],
            "parameters": parameters(
                files.get(SOURCE) or (tree / "parent" / SOURCE).read_text()
            ),
            "public_outcomes": digest(values),
            "different": diffs,
        }
        print(
            name,
            len(prior[name]["failed"]),
            len(changed["failed"]),
            len(diffs),
            flush=True,
        )
    return {
        "original": digest(original),
        "variant": digest(test),
        "calls": calls,
        "probe": digest(MATRIX),
        "cases": len(key),
        "results": findings,
    }


def verify():
    d = read(HERE / "attrs_diagnostic.json")
    require(
        d["probe"] == digest(MATRIX) and d["cases"] == 360 and len(d["calls"]) == 10,
        "diagnostic drift",
    )
    audits = read(HERE / "agents/audit.json")["suites"]
    for name, item in d["results"].items():
        if name.startswith("attrs-"):
            entry = read(HERE / "agents/attempts" / (name + ".json"))
            base = audits[digest(["attrs", entry["diff"]])]
            require(item["original"] == base["failed"], "primary failures altered")
        require(
            (not item["different"])
            == (item["public_outcomes"] == d["results"]["target"]["public_outcomes"]),
            "public outcome drift",
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--record", action="store_true")
    opt = p.parse_args()
    if opt.work:
        result = measure(opt.work.resolve())
        path = HERE / "attrs_diagnostic.json"
        if opt.record:
            store(path, result)
        require(result == read(path), "diagnostic replay drift")
    verify()
