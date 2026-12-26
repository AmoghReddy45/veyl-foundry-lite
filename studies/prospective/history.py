"""Verify the public sequence against Git objects in an unshallow branch checkout."""

import re
import subprocess
from datetime import datetime

from lab import ROOT, read, require
from measure import verify_selection


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def verify(folder):
    record = read(ROOT / "draw.json")
    design = record["design_commit"]
    additional = record["supplement_commit"]
    receipt = record["receipt_commit"]
    require(
        all(re.fullmatch("[0-9a-f]{40}", v) for v in [design, additional, receipt]),
        "commit id format",
    )
    require(
        git("rev-parse", design + "^") == "1f1ec8fcd3f88005b716f77075959dee8aef51ce",
        "unexpected design parent",
    )
    require(
        git("rev-parse", receipt + "^") == additional
        and git("rev-parse", additional + "^") == design,
        "receipt parent chain",
    )
    dates = []
    for rev, files in [
        (design, ["PROTOCOL.md", "commitment.json"]),
        (additional, ["supplement.json"]),
        (receipt, ["receipt.json"]),
    ]:
        paths = ["studies/prospective/" + f for f in files]
        require(
            sorted(git("diff", "--name-only", rev + "^", rev).splitlines())
            == sorted(paths),
            "unexpected publication",
        )
        for f, path in zip(files, paths, strict=True):
            require(
                subprocess.check_output(["git", "show", rev + ":" + path], cwd=ROOT)
                == (ROOT / f).read_bytes(),
                "commitment mismatch",
            )
        dates.append(datetime.fromisoformat(git("show", "-s", "--format=%cI", rev)))
    original = "d6964a0c42f74fe9be5a56737e953d11a58d75c1"
    followup = "af586f920e6aa4c8e77c99c774d1590aa07f368c"
    require(
        git("rev-parse", original + "^^") == receipt
        and git("rev-parse", followup + "^") == original,
        "stress audit order",
    )
    # Verify that the original observations have not been rewritten by later work.
    for f in [
        "records/manifest.json",
        "STRESS.md",
        "stress.py",
        "stress_cases.py",
        "stress-controls.json",
    ]:
        rev = original if f.startswith("records/") else followup
        require(
            subprocess.check_output(
                ["git", "show", rev + ":studies/prospective/" + f], cwd=ROOT
            )
            == (ROOT / f).read_bytes(),
            "study object changed " + f,
        )
    require(
        not git("ls-tree", "--name-only", followup, "stress-results.json"),
        "outcomes already included",
    )
    entries, _ = verify_selection(folder)
    earliest = min(datetime.fromisoformat(t["started"]) for t in entries.values())
    latest = max(datetime.fromisoformat(t["ended"]) for t in entries.values())
    require(
        dates[0] < earliest <= latest < dates[2] and earliest < dates[1] < latest,
        "unexpected timeline",
    )
    print(
        "Design",
        dates[0].isoformat(),
        "first CLI",
        earliest.isoformat(),
        "last CLI",
        latest.isoformat(),
        "receipt",
        dates[2].isoformat(),
    )


if __name__ == "__main__":
    verify(ROOT / "records")
