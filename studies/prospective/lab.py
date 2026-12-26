"""Snapshot preparation and shared measurement primitives for the prospective cohort."""

import argparse
import io
import sys
import tarfile
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "repositories"
sys.path.insert(0, str(PRIOR))
from patching import digest, read, store
from runtime import git, run
from study import require

PINS = read(ROOT / "pins.json")
MODULES = {
    "requests": "tests/test_structures.py tests/test_hooks.py",
    "werkzeug": "tests/test_datastructures.py",
    "markdown_it": "tests/test_cmark_spec/test_spec.py::test_spec tests/test_api/test_token.py",
    "yaml": "tests/legacy_tests/test_sort_keys.py tests/legacy_tests/test_resolver.py",
    "jmespath": "tests/test_search.py tests/test_custom_functions.py tests/test_functions.py",
    "tomlkit": "tests/test_api.py tests/test_toml_document.py",
    "tinydb": "tests/test_tables.py tests/test_queries.py",
    "networkx": "networkx/algorithms/shortest_paths/tests/test_weighted.py",
    "more_itertools": "tests/test_recipes.py",
    "pygments": "tests/test_token.py tests/test_regexlexer.py",
    "sqlparse": "tests/test_format.py tests/test_grouping.py tests/test_split.py",
    "semver": "tests/test_bump.py tests/test_compare.py tests/test_parsing.py",
}


def snapshot(work, n):
    pin = PINS[n]
    repo = work / "repos" / n
    if not repo.exists():
        repo.mkdir(parents=True)
        git(repo, "init", "-q")
        git(
            repo,
            "fetch",
            "--depth=1",
            "https://github.com/" + pin["repo"] + ".git",
            pin["sha"],
        )
    raw = git(repo, "archive", "--format=tar", pin["sha"])
    root = work / "snapshots" / n
    if not root.exists():
        root.parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root.parent) as d:
            path = Path(d) / "repo"
            with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
                tar.extractall(
                    path,
                    members=[m for m in tar if m.isfile() or m.isdir()],
                    filter="data",
                )
            if n == "tomlkit":
                sub = work / "repos" / "toml-test"
                rev = "27837d38aa7cc9ff385ed1316a8fef68394395dd"
                require(
                    rev in git(repo, "ls-tree", pin["sha"], "tests/toml-test").decode(),
                    "wrong fixture",
                )
                if not sub.exists():
                    sub.mkdir()
                    git(sub, "init", "-q")
                    git(
                        sub,
                        "fetch",
                        "--depth=1",
                        "https://github.com/BurntSushi/toml-test.git",
                        rev,
                    )
                with tarfile.open(
                    fileobj=io.BytesIO(git(sub, "archive", rev, "tests"))
                ) as fixture:
                    fixture.extractall(
                        path / "tests/toml-test",
                        members=[m for m in fixture if m.isfile() or m.isdir()],
                        filter="data",
                    )
            if n == "semver":
                for f in ("coerce.py", "semverwithvprefix.py"):
                    (path / "tests" / f).write_bytes(
                        (path / "docs/advanced" / f).read_bytes()
                    )
            path.rename(root)
    return root


def tests(work, n, path, verbose=False):
    raw = run(
        PINS[n],
        path,
        work / "venv/bin/python",
        tests=MODULES[n].split(),
        verbose=verbose,
    )
    if raw.get("rc") not in [0, 1] or raw["collection_errors"] or not raw["tests"]:
        raise RuntimeError(f"Incomplete {n}: {str(raw)[-1300:]}")
    return raw["tests"], raw.get("log", "")


def baseline(work, n):
    root = snapshot(work, n)
    result, log = tests(work, n, root, True)
    bad = [k for k, v in result.items() if v == "failed"]
    print(
        n,
        len(result),
        len(bad),
        "failed",
        sum(v == "skipped" for v in result.values()),
        "skipped",
        log[-850:] if bad else "",
        flush=True,
    )
    return result


def snapshot_digest(path):
    return digest(
        {
            p.relative_to(path).as_posix(): digest(p.read_bytes())
            for p in path.rglob("*")
            if p.is_file()
        }
    )


def prepare(work, record=False):
    def one(n):
        try:
            values = baseline(work, n)
            require(
                "failed" not in values.values() and "passed" in values.values(),
                n + " failed baseline",
            )
            return {"tests": values, "source": snapshot_digest(work / "snapshots" / n)}
        except Exception as e:
            print(n, str(e)[:1400], flush=True)
            return None

    with ThreadPoolExecutor(3) as pool:
        facts = dict(zip(PINS, pool.map(one, PINS), strict=True))
    require(all(facts.values()), "baseline incomplete")
    if record:
        store(ROOT / "parents.json", facts)
    require(read(ROOT / "parents.json") == facts, "parent drift")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--record", action="store_true")
    opts = parser.parse_args()
    prepare(opts.work.resolve(), opts.record)
