"""Reuse the pinned checkout and restricted worker code from the prospective trial."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent / "prospective"
sys.path.insert(0, str(PREV))
import lab
from lab import (
    read,
    digest as digest,
    store as store,
    require,
    run as run,
    PRIOR as PRIOR,
)

PINS = read(ROOT / "pins.json")
MODULES = {
    **{n: v for n, v in lab.MODULES.items() if n in PINS},
    "jinja2": "tests/test_lexnparse.py tests/test_idtracking.py tests/test_core_tags.py",
    "tinycss2": "tests/test_tinycss2.py",
    "dotenv": "tests/test_parser.py tests/test_variables.py",
    "parso": "test/test_parser_tree.py test/test_get_code.py test/test_fstring.py",
}
# The preceding study's module holds source pins and module rosters globally.
# Configure the imported helper only in this process, leaving its files intact.
lab.PINS = PINS
lab.MODULES = MODULES
lab.ROOT = ROOT


def extra(work):
    import io, tarfile
    from runtime import git

    root = lab.snapshot(work, "tinycss2")
    commit = "530ab150796b959240fb09eae3b764d8bae6d182"
    require(
        commit
        in git(
            work / "repos/tinycss2",
            "ls-tree",
            PINS["tinycss2"]["sha"],
            "tests/css-parsing-tests",
        ).decode(),
        "CSS fixtures",
    )
    repo = work / "repos/css-tests"
    if not repo.exists():
        repo.mkdir()
        git(repo, "init", "-q")
        git(
            repo,
            "fetch",
            "--depth=1",
            "https://github.com/SimonSapin/css-parsing-tests.git",
            commit,
        )
    out = root / "tests/css-parsing-tests"
    if not (out/"component_value_list.json").is_file():
        with tarfile.open(
            fileobj=io.BytesIO(git(repo, "archive", "--format=tar", commit))
        ) as archive:
            archive.extractall(
                out,
                members=[m for m in archive if m.isfile() or m.isdir()],
                filter="data",
            )


def sources(work):
    baseline = read(ROOT / "parents.json")
    require(set(baseline) == set(PINS), "incomplete parents")
    for n, row in baseline.items():
        require(
            lab.snapshot_digest(work / "snapshots" / n) == row["source"],
            "parent drift " + n,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    extra(args.work.resolve())
    lab.prepare(args.work.resolve(), args.record)
    sources(args.work.resolve())
