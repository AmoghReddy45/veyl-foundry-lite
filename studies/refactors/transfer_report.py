"""Recount three banks and compare only the two unused implementations per task."""

import argparse
import json
import tempfile
from fractions import Fraction
from itertools import combinations
from math import comb
from pathlib import Path

import transfer
import challenge
from transfer import REVIEWED, ROOT, bank, digest, read, require
from evaluate import evidence
from inspector import METHODS, pack
from recount import sign, spend, valid
from summarize import compare, cost, dump
from rules import coherent

OUT = ROOT / "transfer"
NAMES = {**METHODS, "development": "Development miss"}


def verify_ceiling():
    _, trial, audits, projections = challenge.verify(ROOT / "diagnostic")
    suite = challenge.inputs()
    for n, group in transfer.groups().items():
        for h in group.values():
            for kind, results in [("probe", trial["results"]), ("reserved", audits)]:
                expected = [c["answer"] for c in suite[n][kind]]
                require(digest(results[h]) == digest(expected), "second panel drift")
            require(projections[h] == ["match"] * 27, "projection drift")
        require(trial["choices"][n]["ties"] == list(range(6)), "unexpected split")


def approval(q, got, choice, upstream):
    passed = [digest(v) == digest(c["answer"]) for v, c in zip(got, q, strict=True)]

    def uniform(indices):
        return Fraction(sum(passed[i] for i in indices), len(indices))

    answers = {
        "visible": 1,
        "upstream": int(upstream),
        "coherence": int(
            all(coherent(c["args"], v) for c, v in zip(q, got, strict=True))
        ),
        "simple": int(passed[0]),
        "longest": int(passed[choice["longest"]]),
        "disagreement": uniform(choice["disagreement"]["ties"]),
        **{
            "random_" + str(k): Fraction(comb(sum(passed), k), comb(6, k))
            for k in range(1, 6)
        },
        "all_six": int(all(passed)),
        "development": uniform(choice["development_misses"] or list(range(6))),
    }
    for k in range(1, 7):
        name = "all_six" if k == 6 else "random_" + str(k)
        require(
            spend(passed, combinations(range(6), k)) == answers[name], "random count"
        )
    require(
        answers["coherence"]
        == all(valid(c["args"][0], v) for c, v in zip(q, got, strict=True)),
        "coherence",
    )
    return {m: str(answers[m]) for m in NAMES}


def recount():
    verify_ceiling()
    _, _, details = evidence(ROOT / "records")
    probes, outputs, languages = transfer.verify(OUT)
    plans = transfer.plan(probes)
    rows, log, misses = [], [], []
    for n, group in transfer.groups().items():
        choice = plans[n]
        q = bank()[n]["probe"]
        reserved = bank()[n]["reserved"]
        a, b = [h for k, h in group.items() if k != REVIEWED[n]]
        split = [i for i in range(6) if probes[a][i] != probes[b][i]]
        require(
            choice["disagreement"]["ties"] == (split or list(range(6))),
            "paired selection",
        )
        require(choice["longest"] == 5, "longest")
        for k, h in group.items():
            inspected = k == REVIEWED[n]
            seen = probes[h] + outputs[h]
            failed = []
            for i, (case, v) in enumerate(zip(q + reserved, seen, strict=True)):
                if digest(v) == digest(case["answer"]):
                    continue
                failed.append(i)
                misses.append(
                    dict(
                        case=k,
                        phase="probe" if i < 6 else "reserved",
                        number=i + 1 if i < 6 else i - 5,
                        input=case["args"],
                        expected=case["answer"],
                        returned=v,
                        language=None if i < 6 else languages[h][i - 6],
                    )
                )
            problems = [i - 6 for i in failed if i >= 6]
            text = [
                i
                for i, v in enumerate(outputs[h])
                if type(v) != list or len(v) != 2 or v[1] != reserved[i]["answer"][1]
            ]
            language = [i for i, v in enumerate(languages[h]) if v != "match"]
            require(problems == text == language, "sensitivity changed")
            log.append(
                dict(
                    case=k,
                    role="development" if inspected else "comparison",
                    probe_misses=" ".join(str(i + 1) for i in failed if i < 6),
                    templates=" ".join(
                        str(i + 1) for i in sorted({v % 6 for v in problems})
                    ),
                    exact=len(problems),
                    text=len(text),
                    language=len(language),
                )
            )
            if inspected:
                continue
            methods = approval(q, probes[h], choice, not details[h]["failed"])
            rows.append(
                dict(
                    case=k,
                    repository=n,
                    workflow=n + "-rename",
                    audit="fail" if problems else "pass",
                    **methods,
                )
            )
    return rows, log, misses, (probes, outputs, languages), plans


def analyze(rows):
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "paired.csv"
        f.write_text(dump(rows))
        pair = compare(f, "longest", "disagreement")
    results = {}
    for name in NAMES:

        def total(label):
            return float(sum(Fraction(r[name]) for r in rows if r["audit"] == label))

        a, b = cost(name) if name != "development" else (6, 1)
        results[name] = dict(
            wrong=total("fail"),
            kept=total("pass"),
            answers=a * 10,
            runs=b * len(rows) + (60 if name == "development" else 0),
        )
    # Independent exhaustive enumeration of signs at the project level.
    effects = []
    for n in REVIEWED:
        cases = [r for r in rows if r["repository"] == n]
        require(len(cases) == 2, "paired roster")
        delta = (
            sum(
                Fraction(r["longest"]) - Fraction(r["disagreement"])
                for r in cases
                if r["audit"] == "fail"
            )
            / 2
        )
        require(float(delta) == pair["by_repository"][n], "effect")
        effects.append(delta)
    require(sign(effects) == pair["inference"]["sign_p"], "sign test")
    return dict(pair=pair, methods=results)


def viewer(rows, stats, raw, plans):
    probes, outputs, languages = raw
    clients = pack()["clients"]
    by_id = {r["case"]: r for r in rows}
    for n, item in clients.items():
        item["attempts"] = [r for r in item["attempts"] if r["id"] in by_id]
        item["choice"] = plans[n]["disagreement"]
        item["cases"] = bank()[n]["probe"] + bank()[n]["reserved"]
        for r in item["attempts"]:
            h = r["sha"]
            r["projection"] = languages[h]
            r["approvals"] = by_id[r["id"]]
            r["missed"] = {
                i: v
                for i, v in enumerate(probes[h] + outputs[h])
                if digest(v) != digest(item["cases"][i]["answer"])
            }
    data = dict(
        clients=clients,
        strategies=list(NAMES.items()),
        default="longest",
        analysis={"primary": stats},
    )
    template = (ROOT / "inspector.template").read_text()

    def swap(start, end, body):
        nonlocal template
        i = template.index(start)
        j = template.index(end, i + len(start))
        template = template[:i] + body + template[j:]

    swap(
        "<h1>",
        '<div id="totals">',
        """<h1>When both patches agree and fail</h1>
<p>Both JavaScript patches rewrote a plain variable in a labeled block. Disagreement skipped that probe. Inspect the 20 comparison submissions after two earlier audits found zero failures.</p>
""",
    )
    swap(
        '<option value="primary">',
        "</select>",
        '<option value="primary">Exploratory audit</option>',
    )
    swap(
        "<h2>What was held back?",
        "</section>",
        """<h2>What was held back?</h2>
<h3>Two earlier audits</h3><p>All 30 original Codex patches passed 26 reserved inputs and a second set of 27 per project. We read one implementation per project and used those ten to design targeted cases. All patches were already public.</p>
<h3>Within each project</h3><p>The other two implementations appear here. We froze the tests before running them on this pair. Disagreement selects uniformly among probes where the outputs differ, falling back to uniform sampling. Q6 is longest. The development rule picks among misses of the inspected patch or among all six when none fail.</p>
<h3>Six reserved templates</h3><p>Each has three spellings. A mismatch in any edit or final string fails the submission. All mismatches also changed the separate language check. Tree-sitter checks JavaScript syntax roles. SQLite checks the query plan and resolves the requested alias. No submission was altered.</p>
<h3>Limits</h3><p>Only two projects separate the graders. The targeted probes and reserved templates exercise related situations. We cannot infer population rates or a general winner. Human judgment is pending.</p>
""",
    )
    for old, new in [
        ("Source migrations", "Exploratory transfer"),
        ("26 reserved inputs", "18 reserved inputs"),
        ("'Session '+(i+1)", "'Session '+s.id.split('-').pop()"),
        (
            "'Eligible',primary.cases,30,'visible passes'",
            "'Comparison',primary.cases,30,'10 used for design'",
        ),
        (
            "(i<19?'First variant':'Second variant')",
            "('Variant '+(1+Math.floor((i-6)/6)))",
        ),
        ("(i-6)%13", "(i-6)%6"),
        (
            "Only the primary analysis determines the default.",
            "Development includes 60 runs on inspected patches. The original default stands. Two projects drive the difference.",
        ),
    ]:
        require(old in template, "template drift")
        template = template.replace(old, new)
    return template.replace(
        "__DATA__",
        json.dumps(data, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c"),
    )


def build(write=False):
    rows, log, misses, raw, plans = recount()
    stats = analyze(rows)

    def output(name, text):
        f = ROOT / name
        if write:
            f.write_text(text)
        require(f.read_text() == text, name + " drift")

    output("transfer/paired.csv", dump(rows))
    output("transfer/pending.csv", dump([{**v, "audit": "pending"} for v in rows]))
    output("transfer/inventory.csv", dump(log))
    for name, data in [("summary", stats), ("misses", misses)]:
        output(
            "transfer/" + name + ".json",
            json.dumps(data, indent=2, sort_keys=True) + "\n",
        )
    output("transfer.html", viewer(rows, stats, raw, plans))
    print(
        "Both earlier ceilings verified. Exploratory comparison",
        stats["pair"]["labels"],
    )
    for k, s in stats["methods"].items():
        print(k, s["wrong"], "wrong", s["kept"], "kept")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    build(parser.parse_args().write)
