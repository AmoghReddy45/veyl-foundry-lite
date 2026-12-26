"""Render a reviewable summary. Detailed measurements live in the CSV and JSON files."""

import argparse
import csv

from parents import ROOT, PINS, read, require
from history_report import verify
from episodes import panel, RESERVED
from explorer import METHODS, OPERATIONS


def table(head, rows):
    def line(x):
        return "| " + " | ".join(map(str, x)) + " |"

    return "\n".join(
        [
            line(head),
            line(["---"] + ["---:"] * (len(head) - 1)),
            *[line(r) for r in rows],
        ]
    )


def pct(x):
    return "—" if x is None else f"{x * 100:.2f}%"


def points(x):
    return "—" if x is None else f"{100 * x:+.2f}"


def span(v):
    return "—" if v is None else " to ".join(map(points, v))


def build(folder):
    summary = verify(folder)
    main = summary["comparisons"]["primary"]
    with (folder / "attempts.csv").open() as stream:
        attempts = list(csv.DictReader(stream))
    perf = []
    for repo in PINS:
        t = main["by_repository"].get(repo)
        group = [r for r in attempts if r["repository"] == repo and r["patch"]]
        perf.append(
            [
                repo,
                OPERATIONS[repo][3],
                len(group),
                sum(int(r["files"]) > 1 for r in group),
                sum(bool(int(r["regressions"])) for r in group),
                sum(r["reserved"] == "pass" for r in group),
                t["methods"]["fresh"]["wrong"] if t else "—",
                t["methods"]["retained"]["wrong"] if t else "—",
                points(main["deltas"].get(repo)),
            ]
        )
    matrix = table(
        [
            "Repository",
            "Watched component",
            "Eligible",
            "Multi-file",
            "Upstream failures¹",
            "Passes",
            "Fresh wrong",
            "Retained wrong",
            "Δ pp",
        ],
        perf,
    )
    strategies = table(
        [
            "Method",
            "Answers",
            "Executions",
            "Wrong",
            "Kept",
            "Wrong / eligible²",
            "Kept / eligible²",
            "Accepted / failed",
            "Rejected / passed",
        ],
        [
            [
                label,
                m["answers"],
                m["runs"],
                f"{m['wrong']:.2f}",
                f"{m['kept']:.2f}",
                *[
                    pct(m[k])
                    for k in (
                        "macro_wrong",
                        "macro_kept",
                        "false_approval",
                        "false_rejection",
                    )
                ],
            ]
            for key, label in METHODS.items()
            for m in [main["methods"][key]]
        ],
    )
    modes = table(
        [
            "Analysis",
            "Repos",
            "Eligible",
            "Passes",
            "Wins / losses / ties",
            "Δ pp",
            "Bootstrap 95%",
            "Omit one",
            "Sign p",
        ],
        [
            [
                name,
                p["n"],
                x["n"],
                x["passes"],
                f"{p['win']} / {p['loss']} / {p['tie']}",
                points(p["delta"]),
                span(p["interval"]),
                span(p["loo"]),
                f"{p['p']:.5g}",
            ]
            for name in ("primary", "unique", "combined")
            for x in [summary["comparisons"][name]]
            for p in [x["test"]]
        ],
    )
    reserved = panel()["reserved"]
    families = table(
        ["Family", "Scripts", "Cases per submission", "Submissions with a mismatch"],
        [
            [
                group,
                len(items),
                sum(s in items for s, k, t in reserved),
                summary["failed_families"][group],
            ]
            for group, items in RESERVED.items()
        ],
    )
    controls = read(ROOT / "controls.json")
    faults = table(
        [
            "Repository",
            "No rollback · probes",
            "No rollback · reserved",
            "Broken undo · probes",
            "Broken undo · reserved",
        ],
        [
            [
                n,
                *[
                    len(controls[n][phase][fault])
                    for fault in ("leaky", "skip_undo")
                    for phase in ("probe", "reserved")
                ],
            ]
            for n in PINS
        ],
    )
    return f"""# Paired audit tables

[Experiment](README.md) · [All scheduled sessions](records/attempts.csv) · [Eligible paired cases](records/paired.csv) · [Rebuild](METHODS.md)

## Exposure by repository

Three sessions per row. Passes require agreement on all 252 continuation cases. The primary effect is fresh minus retained wrong approvals per eligible submission, in percentage points. Positive values favor the retained reference.

{matrix}

¹ Eligible submissions failing at least one previously passing upstream test. These failures enter only the combined sensitivity.

## Primary comparisons

Wrong counts audit failures approved in expectation. Kept counts audit passes approved in expectation. Each observer reads one projected value. A six-question rule can choose one answer after running six probes per submission. Reading both ways can reuse the six answers. Upstream tests have separate cost and are excluded from probe execution counts.

{strategies}

² Weight repositories equally. The final two columns pool submissions and condition on the audit verdict. A dash means the relevant denominator is zero.

## Prespecified analysis and sensitivities

Only the primary row can change the default. Unique collapses identical diffs within a task and recomputes adaptive choices. Combined requires upstream compatibility as well as continuation success. The exact sign test excludes ties. When all repositories tie, the analysis returns 1 by convention and the standalone CLI omits the uninformative test.

{modes}

## Where did behavior diverge?

Each submission can contribute to multiple families, at most once per family. The three history limits and two constructor paths multiply six scripts into 36 cases per family.

{families}

## Deliberately broken controls

Counts of cases that detected each fault among the six probes and the 252 reserved scripts with parameters. These controls exercise one fault at a time and do not estimate natural prevalence.

{faults}

## Secondary check

The separate [equal-value diagnostic](SUPPLEMENT.md) produced {len(summary["secondary_identity_mismatches"])} mismatches among {main["n"]} eligible submissions. The [raw observations](records/identity.json) are indexed by the same patch keys as the primary records. This check does not change the primary outcome.
"""


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    path = ROOT / "TABLES.md"
    page = build(ROOT / "records")
    if not args.check:
        path.write_text(page)
    require(page == path.read_text(), "table drift")
    print("Verified detailed tables.")
