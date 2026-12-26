"""Verify the public commitment chain and session times using full Git objects."""

import re
import subprocess
from datetime import datetime

from parents import ROOT, read, require
from evaluate_history import locked


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check():
    history = read(ROOT / "history.json")
    base, design, supplement, receipt, clients = [
        history[x] for x in ("base", "design", "supplement", "receipt", "clients")
    ]
    require(
        all(
            re.fullmatch("[a-f0-9]{40}", v)
            for v in (base, design, supplement, receipt, clients)
        ),
        "bad revision",
    )
    require(base == "75adfd5e9ab4dc13a2bd0d78857e88522467ae61", "wrong parent")
    times = []
    for parent, sha, names in (
        (base, design, ["PROTOCOL.md", "commitment.json"]),
        (design, supplement, ["identity-commitment.json", "SUPPLEMENT.md"]),
        (supplement, receipt, ["receipt.json"]),
        (receipt, clients, ["client-lock.json"]),
    ):
        require(git("rev-parse", sha + "^").decode().strip() == parent, "history drift")
        actual = git("diff", "--name-only", parent, sha).decode().splitlines()
        require(
            sorted(actual) == sorted("studies/savepoints/" + name for name in names),
            "unexpected early publication",
        )
        for name in names:
            require(
                git("show", sha + ":studies/savepoints/" + name)
                == (ROOT / name).read_bytes(),
                "wrong commitment object",
            )
        times.append(
            datetime.fromisoformat(
                git("show", "-s", "--format=%cI", sha).decode().strip()
            )
        )
    rows, _, _ = locked(ROOT / "records")
    first = min(datetime.fromisoformat(t["started"]) for t in rows.values())
    last = max(datetime.fromisoformat(t["ended"]) for t in rows.values())
    require(times[0] < first < times[1] < last < times[2] < times[3], "commit sequence")
    require(
        sum(datetime.fromisoformat(t["ended"]) < times[1] for t in rows.values()) == 18,
        "supplement timing",
    )
    print(
        "Design, first session, supplement, last session, receipt and client lock",
        *[v.isoformat() for v in [times[0], first, times[1], last, times[2], times[3]]],
    )


if __name__ == "__main__":
    check()
