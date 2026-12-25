"""Build a standalone viewer from verified records, with no external requests."""

import argparse
import json
from pathlib import Path

from moov.reproduce import inventory
from moov.verify import verify

HERE = Path(__file__).resolve().parent


def render():
    billing = json.loads((HERE / "billing/results.json").read_text())
    report = json.loads((HERE / "moov/results.json").read_text())
    if not report["full"]:
        raise ValueError("A full run is required")
    verify(report)
    data = json.dumps(
        {"billing": billing, "moov": report, "history": inventory()},
        sort_keys=True,
        separators=(",", ":"),
    ).replace("<", r"\u003c")
    return (HERE / "report.template").read_text().replace("@@DATA@@", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = HERE / "index.html"
    content = render()
    if args.check:
        if output.read_text() != content:
            raise SystemExit("Stale report. Run python studies/report.py")
    else:
        output.write_text(content)
