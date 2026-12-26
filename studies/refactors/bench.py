"""Controls and independent candidate execution on the restricted interpreter."""

import argparse
import inspect
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from parents import PINS, ROOT, sources, run, require, store, digest, read
from contracts import jobs, imports
from corpus import panel, BOOK


def worker(work, tree, name, program):
    return run(PINS[name], tree, work / "venv/bin/python", probe=program)


def exercise(inputs):
    out = []
    for source, old, new in inputs:
        try:
            out.append([plan_rename(source, old, new), rename_symbol(source, old, new)])
        except BaseException as e:
            out.append({"error": type(e).__name__})
    return out


def measure(work, tree, name, phase):
    inputs = [v["args"] for v in panel()[name][phase]]
    code = (
        imports(name, PINS[name])
        + inspect.getsource(exercise)
        + f"\nresult=exercise({inputs!r})"
    )
    out = worker(work, tree, name, code)
    require("result" in out and len(out["result"]) == len(inputs), str(out)[:140])
    return out["result"]


def check(n, pairs):
    import io

    for j, (before, after) in enumerate(pairs):
        try:
            for text in (before, after):
                if n == "parso":
                    import parso

                    parso.parse(text, version="3.11", error_recovery=False)
                    compile(text, "example", "exec")
                if n == "jinja2":
                    import jinja2

                    jinja2.Environment().parse(text)
                if n == "jmespath":
                    import jmespath

                    jmespath.compile(text)
                if n == "dotenv":
                    from dotenv.parser import parse_stream

                    assert not any(x.error for x in parse_stream(io.StringIO(text)))
                if n == "tomlkit":
                    import tomlkit, tomllib

                    tomlkit.parse(text)
                    tomllib.loads(text)
                if n == "yaml":
                    import yaml

                    list(yaml.compose_all(text, Loader=yaml.SafeLoader))
                if n == "sqlparse":
                    import sqlparse

                    assert len(sqlparse.parse(text)) == 1
                    assert str(sqlparse.parse(text)[0]) == text
                if n == "tinycss2":
                    import tinycss2

                    assert not any(
                        x.type == "error" for x in tinycss2.parse_stylesheet(text)
                    )
                if n == "pygments":
                    from pygments.lexers.javascript import JavascriptLexer

                    assert (
                        "".join(
                            t
                            for _, _, t in JavascriptLexer().get_tokens_unprocessed(
                                text
                            )
                        )
                        == text
                    )
            if n == "markdown_it":
                from markdown_it import MarkdownIt

                a, b = {}, {}
                md = MarkdownIt("commonmark")
                assert md.render(before, a) == md.render(after, b)
                assert set(a["references"]) in ({"BADGE"}, {"METER"})
                assert set(b["references"]) in ({"SIGNALKEY"}, {"KIND_ID"})
        except BaseException as e:
            return [j, type(e).__name__, str(e)[:80], before, after]
    return len(pairs)


def controls(work):
    def one(n):
        tree = work / "snapshots" / n
        job = jobs(PINS)[n]
        raw = worker(work, tree, n, job["public"])
        require(raw.get("error", "").startswith("ImportError:"), str(raw))
        data = panel()[n]
        pairs = []
        for phase, count in [("probe", 6), ("reserved", 26)]:
            group = data[phase]
            require(len(group) == count, "size")
            for item in group:
                pairs.append((item["args"][0], item["answer"][1]))
            require(any(x != y for x, y in pairs), "vacuous")
        require(
            len(set(BOOK[n])) == 19 and len(set(x for x, y in pairs)) == 32,
            "overlap " + n,
        )
        out = worker(
            work, tree, n, inspect.getsource(check) + f"\nresult=check({n!r},{pairs!r})"
        )
        print(n, out, flush=True)
        return {"checked": out, "unchanged": "ImportError", "panel": digest(data)}

    with ThreadPoolExecutor(4) as pool:
        facts = dict(zip(PINS, pool.map(one, PINS), strict=True))
    require(all(t["checked"] == {"result": 32} for t in facts.values()), "examples")
    return facts


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    work = args.work.resolve()
    sources(work)
    facts = controls(work)
    path = ROOT / "controls.json"
    if args.record:
        store(path, facts)
    require(facts == read(path), "control drift")
