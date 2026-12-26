"""Build a self-contained offline report from verified measurements."""

import argparse
import json

from challenge import CASES
from design import SPECS, domain
from lab import PINS, ROOT, digest, read, require
from measure import evidence, remaining
from report import verify
from coverage_curve import miss
import stress

LABELS = {
    "primary": "Sample + regression",
    "sample_only": "Sample only",
    "census": "Grid + regression",
    "unique": "Distinct patches",
    "informative": "Disputed outputs",
}


def pack(folder):
    result = verify(folder)
    entries, selection, ev = evidence(folder)
    contract = read(folder / "challenge-results.json")["outcomes"]
    keys = read(ROOT / "controls.json")
    parents = read(ROOT / "parents.json")
    boundaries = read(ROOT / "boundaries.json")
    curve = read(folder / "curve.json")
    stress_failures = stress.verify(folder)
    exercise = read(ROOT / "stress-results.json")["outcomes"]
    references = read(ROOT / "stress-controls.json")["cases"]
    diffs = {}
    detection = {b: 0 for b in (0, 1, 3, 6, 12, 24, 48, 96)}
    items = {}
    for name, spec in SPECS.items():
        task = result["workflows"][name]
        inputs = domain(spec)
        answers = keys[name]["outputs"]
        pool = keys[name]["pool"]
        tests = parents[spec.repo]["tests"]
        cases = []
        for k, t in entries.items():
            if t["job"] != name:
                continue
            g = selection["gates"][k]
            sha = g["patch"]
            code = digest(t["diff"])
            diffs[code] = t["diff"]
            case = {
                "id": k,
                "code": code,
                "files": len(t["changes"]),
                "status": g["status"],
                "public": g["visible"],
                "seconds": t["seconds"],
                "session": t["status"],
                "tokens": t["usage"].get("output_tokens"),
                "sha": sha,
            }
            if sha:
                r = ev[sha]
                witness = None
                if r["all_misses"]:
                    i = (r["sample_misses"] or r["all_misses"])[0]
                    raw = read(folder / "audit" / (sha + ".json"))
                    witness = [
                        i,
                        inputs[i],
                        answers[i],
                        raw["outcomes"][remaining(name).index(i)],
                    ]
                case.update(
                    {
                        "issues": len(r["all_misses"]),
                        "misses": len(r["sample_misses"]),
                        "witness": witness,
                        "failed": r["failed"],
                        "sample_ok": not r["failed"] and not r["sample_misses"],
                        "grid_ok": not r["failed"] and not r["all_misses"],
                        "challenge_ok": digest(contract[sha])
                        == digest({"result": CASES[name]["expected"]}),
                        "challenge": contract[sha],
                        "stress": exercise[sha],
                        "stress_ok": k not in stress_failures,
                        "q": selection["observations"][sha],
                        "bad_q": [
                            i
                            for i, (pos, observed) in enumerate(
                                zip(pool, selection["observations"][sha], strict=True)
                            )
                            if digest(observed) != digest(answers[pos])
                        ],
                        "n95": curve["rows"][k]["tests_for_95pct"],
                    }
                )
            cases.append(case)
        population = task["grid"] - 7
        witnesses = len(set(keys[name]["witnesses"]) - set(pool))
        for budget in detection:
            detection[budget] += float(miss(population, witnesses, budget))
        items[name] = {
            "mutation": {
                "n": witnesses,
                "seen": task["mutant_seen"],
                "pool": task["mutant_seen_in_pool"],
            },
            "stress": {
                "text": stress.CASES[name][0].__doc__,
                "code": stress.program(name),
                "key": {"result": stress.CASES[name][1]},
                "reference": references[name]["reference"],
                "ok": stress.passed(name, references[name]["reference"]),
            },
            "title": spec.__doc__,
            "repo": PINS[spec.repo]["repo"],
            "sha": PINS[spec.repo]["sha"],
            "request": spec.request,
            "roster": list(tests.values()).count("passed"),
            "trials": sorted(cases, key=lambda c: c["id"]),
            "visible": [inputs[0], answers[0]],
            "questions": [[inputs[i], answers[i]] for i in pool],
            "reason": boundaries[name][1],
            "plan": selection["plans"][name],
            "sample": task["sample_ids"],
            "grid": task["grid"] - 7,
            "extra": CASES[name],
        }
    return {
        "totals": result["totals"],
        "workflows": items,
        "code": diffs,
        "strategies": {
            m: {k: v for k, v in result["comparisons"][m].items() if k != "tasks"}
            for m in LABELS
        },
        "curve": {k: round(v, 6) for k, v in detection.items()},
        "mutants_seen": result["mutation_hits"],
        "stress_passed": result["totals"]["qualified"] - len(stress_failures),
        "labels": LABELS,
        "seed": read(ROOT / "draw.json")["receipt_commit"],
    }


def render(data):
    raw = json.dumps(
        data, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).replace("<", "\\u003c")
    return (ROOT / "viewer.template").read_text().replace("__DATA__", raw)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    path = ROOT / "index.html"
    page = render(pack(ROOT / "records"))
    if not args.check:
        path.write_text(page)
    require(page == path.read_text(), "explorer drift")
    print("Offline viewer verified.")
