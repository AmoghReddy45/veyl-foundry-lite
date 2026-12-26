"""Render the counts and reviewer-facing comparisons from committed evidence."""

from summarize import check, MODES, METHODS
from inspector import METHODS as TITLES
from parents import ROOT, read, require
import argparse
import csv


def fmt(value):
    return "—" if value is None else f"{value:.3f}".rstrip("0").rstrip(".")


def pp(value):
    return f"{100 * value:+.2f}"


def interval(pair):
    return "—" if not pair else " to ".join(map(pp, pair))


def render():
    summary = check(ROOT / "records")
    s = summary["analysis"]["primary"]
    pair = s["pair"]
    lines = [
        "# Paired results",
        "",
        "[Study](README.md) · [Protocol](PROTOCOL.md) · [Session inventory](records/attempts.csv) · [Approval probabilities](records/paired.csv) · [All mismatches](records/mismatches.csv)",
        "",
        "## Original submissions",
        "",
        "Each row covers three scheduled sessions. The last four outcome columns count eligible submissions with at least one deviation. The effect is the reduction in wrong approvals per eligible submission, in percentage points. Positive values favor disagreement. Each selected question in a tie has equal probability.",
        "",
        "| Repository | Eligible | Chosen by disagreement | Exact failures | Text failures | Language deviations | Upstream failures | Effect |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    with (ROOT / "records/attempts.csv").open() as f:
        rows = list(csv.DictReader(f))
    for n, plan in sorted(s["plans"].items()):
        group = [t for t in rows if t["repository"] == n and t["patch"]]
        counts = [
            sum(int(t[k]) > 0 for t in group)
            for k in (
                "reserved_errors",
                "text_errors",
                "projection_errors",
                "regressions",
            )
        ]
        picks = (
            "all tied"
            if len(plan["ties"]) == 6
            else ", ".join("Q" + str(j + 1) for j in plan["ties"])
        )
        effect = pp(pair["by_repository"][n]) if group else "—"
        lines.append(
            f"| {n} | {len(group)} | {picks} | "
            + " | ".join(map(str, counts))
            + f" | {effect} |"
        )
    lines += [
        "",
        "## How much does a check buy?",
        "",
        "Wrong counts approvals of audit failures. Kept counts approvals of audit passes. Miss rate conditions on failing submissions and loss rate on passing submissions. These four columns pool sessions. Weighted wrong and kept use all eligible submissions as denominators and average across repositories. Random and adaptive policies contribute expectations. Costs count additional expected answers and logical probe executions across the panel. Upstream regressions cost separate executions.",
        "",
        "| Grader | Answers | Runs | Wrong | Kept | Miss rate | Loss rate | Weighted wrong | Weighted kept |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    failed, passed = pair["labels"]["fail"], pair["labels"]["pass"]

    def pct(a, b=1):
        return f"{100 * a / b:.1f}%" if b else "—"

    for key in METHODS:
        m = s["methods"][key]
        lines.append(
            "| "
            + " | ".join(
                [
                    TITLES[key],
                    str(m["answers"]),
                    str(m["runs"]),
                    fmt(m["wrong"]),
                    fmt(m["kept"]),
                    pct(m["wrong"], failed),
                    pct(passed - m["kept"], passed),
                    pct(m["wrong_rate"]),
                    pct(m["kept_rate"]),
                ]
            )
            + " |"
        )
    lines += [
        "",
        "## Is the difference stable?",
        "",
        "The effect is longest minus disagreement on wrong approvals. The kept change is disagreement minus longest on approved audit passes. Both use equally weighted repositories and percentage points. The two-sided sign test drops ties. The interval resamples whole repositories 20,000 times. Leave-one-out drops one repository at a time. Flips counts the fewest independent label reversals needed to erase the direction. A dash indicates an undefined statistic.",
        "",
        "| Audit | Pass / total | Wins / losses / ties | Effect | Kept change | Sign p | Bootstrap 95% | Leave-one-out | Flips |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    labels = [
        "Primary",
        "Unique patches",
        "First variants",
        "Text only",
        "Also upstream",
        "Language projection",
    ]
    for mode, label in zip(MODES, labels, strict=True):
        p = summary["analysis"][mode]["pair"]
        t = p["inference"]
        lines.append(
            "| "
            + " | ".join(
                [
                    label,
                    f"{p['labels']['pass']} / {p['cases']}",
                    f"{t['wins']} / {t['losses']} / {t['ties']}",
                    pp(p["wrong_approval_reduction"]),
                    pp(p["retained_pass_change"]),
                    str(t["sign_p"]) if t["sign_p"] is not None else "—",
                    interval(t["bootstrap95"]),
                    interval(t["omit_one"]),
                    str(t["labels_to_erase_direction"]),
                ]
            )
            + " |"
        )
    lines += [
        "",
        "Only the primary row determines the one-answer default. The language projection was added during collection. It accepts some behavior the exact contract excludes. None of these labels incorporate human review.",
        "",
        "## Alternate checks on the answer keys",
        "",
        "Each repository contributes 32 source documents. Changed counts the expected texts that differ from input. Sensitive counts the documents where the language projection distinguishes those versions. The last three columns cover omitting each individual marked edit from otherwise correct outputs. A different projection or a raised exception detects the omission.",
        "",
        "| Package | Changed | Sensitive | Different | Raised | Same |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    from corpus import panel

    suite = panel()
    for n, values in read(ROOT / "native.json").items():
        skipped = [t for _, _, v in values for t in v]
        changed = sum(
            c["args"][0] != c["answer"][1] for k in suite[n].values() for c in k
        )
        lines.append(
            f"| {n} | {changed} | {sum(v[1] for v in values)} | {skipped.count('different')} | {sum(t.startswith('raises:') for t in skipped)} | {skipped.count('same')} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    path = ROOT / "TABLES.md"
    text = render()
    if not args.check:
        path.write_text(text)
    require(text == path.read_text(), "table drift")
    print("Verified paired tables.")
