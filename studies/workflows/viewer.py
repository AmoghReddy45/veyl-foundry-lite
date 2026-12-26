"""Offline candidate and question explorer. All data is escaped before embedding."""

import argparse
from pathlib import Path
from design import ROOT, canonical, load
from workflows import JOBS
from analyze import verify
from replay import inspect


def render(folder):
    report = verify(folder)
    records, pool, audit, review = inspect(folder)
    data = {
        "results": report,
        "workflows": JOBS,
        "records": records,
        "pool": pool,
        "audit": audit,
        "review": review,
        "keys": load(ROOT / "traces.json"),
    }
    safe = canonical(data).replace("<", r"\u003c")
    return (ROOT / "viewer.template").read_text().replace("@@DATA@@", safe)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=ROOT / "records")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = args.path.parent / "index.html"
    page = render(args.path)
    if args.check:
        if target.read_text() != page:
            raise SystemExit("Viewer out of date")
    else:
        target.write_text(page)
