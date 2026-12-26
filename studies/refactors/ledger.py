"""Require the early public commitments and the original parent on the release branch."""

from evaluate import locked
from datetime import datetime
import re
import subprocess

from parents import ROOT, read, require
from secondary import inputs


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def verify():
    chain = read(ROOT / "timeline.json")
    previous = "7c2babe9a765ee230edc29b4ea332268882a08af"
    stamps = []
    for stage, files in [
        ("design", ["PROTOCOL.md", "commitment.json"]),
        ("language", ["SUPPLEMENT.md", "secondary-lock.json"]),
        ("selection", ["receipt.json"]),
    ]:
        commit = chain[stage]
        require(re.fullmatch("[0-9a-f]{40}", commit), "invalid SHA")
        require(
            git("rev-parse", commit + "^").decode().strip() == previous, "parent drift"
        )
        prefix = "studies/refactors/"
        require(
            sorted(git("diff", "--name-only", previous, commit).decode().splitlines())
            == sorted(prefix + f for f in files),
            "early publication drift",
        )
        for name in files:
            require(
                git("show", commit + ":" + prefix + name) == (ROOT / name).read_bytes(),
                "changed lock",
            )
        stamps.append(
            datetime.fromisoformat(
                git("show", "-s", "--format=%cI", commit).decode().strip()
            )
        )
        previous = commit
    git("merge-base", "--is-ancestor", previous, "HEAD")
    rows, _, _ = locked(ROOT / "records")
    first = min(datetime.fromisoformat(t["started"]) for t in rows.values())
    last = max(datetime.fromisoformat(t["ended"]) for t in rows.values())
    require(inputs() == read(ROOT / "secondary-lock.json"), "language check changed")
    require(stamps[0] < first < stamps[1] < last < stamps[2], "chronology")
    print(
        "Design, first start, supplement, last finish, selection",
        *[t.isoformat() for t in (stamps[0], first, stamps[1], last, stamps[2])],
    )


if __name__ == "__main__":
    verify()
