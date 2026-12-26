"""Render Markdown tables from verified analytical records."""

import argparse

from lab import ROOT, read, require, digest
from report import verify, MODES
from design import SPECS
from coverage_curve import miss

METHODS = {
    "visible": "Visible only",
    "boundary": "Fixed boundary",
    "random": "Uniform random",
    "longest": "Longest input",
    "disputed": "Random disputed",
    "disagreement": "Maximum disagreement",
    "all_six": "All six",
}
MODES_LABEL = {
    "primary": "Sample and regressions",
    "sample_only": "Sample alone",
    "census": "Reserved grid and regressions",
    "unique": "Distinct patches",
    "informative": "Disputed outputs only",
}


def pct(x):
    return "—" if x is None else f"{float(100 * x):.2f}%"


def diff(x):
    return "—" if x is None else f"{100 * x:+.2f}"


def span(v):
    return "—" if v is None else " to ".join(map(diff, v))


def table(columns, rows):
    def line(values):
        return "| " + " | ".join(map(str, values)) + " |"

    return "\n".join(
        [line(columns), line(["---"] + ["---:"] * (len(columns) - 1))]
        + [line(r) for r in rows]
    )


def render(folder):
    result = verify(folder)
    data = result["workflows"]
    controls = read(ROOT / "controls.json")
    comparisons = result["comparisons"]
    main = comparisons["primary"]
    tasks = sorted(data, key=lambda n: (SPECS[n].repo, n))

    def link(n):
        return f"[{n}](specs/{n}.py)"

    attempts = table(
        [
            "Repository",
            "Workflow",
            "Eligible",
            "Multi-file",
            "Sample + tests",
            "Reserved grid + tests",
            "All checks",
        ],
        [
            [
                data[n]["repo"],
                link(n),
                *[
                    data[n][k]
                    for k in [
                        "qualified",
                        "multifile",
                        "reserved",
                        "census",
                        "all_clear",
                    ]
                ],
            ]
            for n in tasks
        ],
    )
    methods = table(
        [
            "Method",
            "Answers",
            "Executions",
            "Wrong",
            "Retained",
            "Wrong / eligible¹",
            "Retained / eligible¹",
            "Accepted / failed",
            "Rejected / passed",
        ],
        [
            [
                v,
                m["answers"],
                m["executions"],
                f"{m['wrong']:.2f}",
                f"{m['retained']:.2f}",
                *[
                    pct(m[x])
                    for x in (
                        "macro_wrong",
                        "macro_retained",
                        "false_approval",
                        "false_rejection",
                    )
                ],
            ]
            for k, v in METHODS.items()
            for m in [main["strategies"][k]]
        ],
    )
    outcomes = table(
        [
            "Audit or restriction",
            "Repos",
            "Workflows",
            "Eligible",
            "Passed",
            "Δ in pp",
            "Bootstrap 95%",
            "Omit one repo",
            "W / L / T",
            "Sign p",
        ],
        [
            [
                MODES_LABEL[k],
                m["repos"],
                m["workflows"],
                m["n"],
                m["passed"],
                diff(p["delta"]),
                span(p["interval"]),
                span(p["loo"]),
                f"{p['win']} / {p['loss']} / {p['tie']}",
                f"{p['p']:.4f}",
            ]
            for k in MODES
            for m in [comparisons[k]]
            for p in [m["paired"]]
        ],
    )
    repos = table(
        ["Repository", *[MODES_LABEL[m] for m in MODES]],
        [
            [r, *[diff(comparisons[k]["repository_deltas"].get(r)) for k in MODES]]
            for r in sorted(main["repository_deltas"])
        ],
    )
    diagnostic = []
    for n in tasks:
        x = data[n]
        c = controls[n]
        distinct = len({digest(v) for v in c["outputs"]})
        f = len(set(c["witnesses"]) - set(c["pool"]))
        diagnostic.append(
            [
                link(n),
                x["grid"],
                distinct,
                x["grid"] - 7,
                f,
                "yes" if x["mutant_seen_in_pool"] else "no",
                "yes" if x["mutant_seen"] else "no",
                pct(1 - miss(x["grid"] - 7, f, 24)),
            ]
        )
    controls_table = table(
        [
            "Workflow",
            "Grid",
            "Unique outputs",
            "Reserved",
            "Fault witnesses",
            "Six catch",
            "24 catch",
            "P(catch in 24)",
        ],
        diagnostic,
    )
    expected = read(folder / "curve.json")["curve"]
    curves = table(
        ["Budget", "Candidate executions", "Expected missed grid failures"],
        [
            [
                k,
                expected[k]["logical_executions"],
                f"{expected[k]['expected_misses']:.5f}",
            ]
            for k in sorted(expected, key=int)
        ],
    )
    return f"""# Detailed outcomes

[Study](README.md) · [Methods](METHODS.md) · [Session-level data](records/attempts.csv) · [Full summary](records/results.json)

## Workflow counts

Three attempts per row. Multi-file counts eligible patches only. The two central audits include selected regression tests. All checks also requires agreement on the six probes and the additional contract example. Each workflow name links to its complete specification. None of the outcomes represents human acceptance.

{attempts}

## Primary audit by strategy

Wrong counts accepted submissions failing the audit. Retained counts accepted audit passers. Fractional counts integrate random selections and ties. Answers are per workflow. Executions count logical probe runs per eligible submission. The final two columns pool submissions, conditioned on the primary decision.

{methods}

¹ Average eligible submissions within tasks, tasks within repositories, then repositories equally.

## Adaptive advantage by analysis

Δ is the fixed rate of wrong approvals minus the maximum-disagreement rate in percentage points. Positive favors maximum disagreement. W / L / T counts repositories. Only the first row governs the prespecified decision. The last two rows keep the primary audit and vary eligibility or weighting.

{outcomes}

### Paired differences by repository

{repos}

## What do the controls establish?

Each fault is a deliberately altered reference. The visible case passes all 24 faulty references by construction. Unique outputs count distinct serialized reference responses within one workflow, including the visible case. Distinct inputs need not exercise distinct behavior. Fault witnesses count remaining cases that expose the chosen defect after removing the visible example and six questions. The last two columns compare the actual sample with uniform sampling without replacement.

{controls_table}

## Sampling curve for agent submissions

These expectations count eligible submissions with one or more reserved grid errors that would escape detection in a random sample. The budget is per workflow, capped at its population. The calculation omits upstream tests. See [per-submission detection budgets](records/curve.json) and [joint sensitivity including regressions](records/sensitivity.json).

{curves}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    page = render(ROOT / "records")
    path = ROOT / "TABLES.md"
    if not args.check:
        path.write_text(page)
    require(page == path.read_text(), "tables drift")
    print("Study tables verified.")
