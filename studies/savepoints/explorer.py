"""Deterministic offline explorer for the paired observations and continuation scripts."""

import argparse
import json

from parents import ROOT, PINS, read, digest, require
from history_report import verify
from evaluate_history import evidence
from episodes import panel, compile_log, RESERVED
from run_trial import TASKS
from mutation import FAULTS
from transfer import verify as verify_transfer

OPERATIONS = {
    "click": ["Add option", "Rebind command", "Change help", "Command parameters"],
    "networkx": ["Append stop", "Recreate edge", "Add route", "Edge stops"],
    "requests": ["Register hook", "Replace hooks", "Edit defaults", "Response hooks"],
    "werkzeug": [
        "Append value",
        "Recreate field",
        "Edit second field",
        "Form value list",
    ],
    "tomlkit": ["Append tag", "Replace array", "Edit nearby fields", "TOML array"],
    "rich": ["Add span", "Replace spans", "Append text", "Style spans"],
    "pygments": ["Tag filter", "Replace pipeline", "Add filter", "Filter tags"],
    "markdown_it": ["Add mark", "Replace children", "Edit token", "Child metadata"],
    "sqlparse": [
        "Insert token",
        "Replace identifier",
        "Extend statement",
        "Identifier tokens",
    ],
    "tinydb": ["Insert job", "Recreate table", "Edit metadata", "Jobs table"],
}

METHODS = {
    "visible": "Visible only",
    "regression": "Upstream only",
    "fresh": "Fresh lookup",
    "retained": "Retained reference",
    "random_fresh": "Random · fresh",
    "random_retained": "Random · retained",
    "disagreement_fresh": "Disagreement · fresh",
    "disagreement_retained": "Disagreement · retained",
    "all_fresh": "All six · fresh",
    "all_retained": "All six · retained",
    "all_both": "All twelve reads",
}


def pack(folder):
    result = verify(folder)
    rows, selection, observed = evidence(folder)
    identity = read(folder / "identity.json")
    controls = read(ROOT / "controls.json")
    tests = read(ROOT / "parents.json")
    tasks = {}
    calibration = read(ROOT / "calibration.json")
    suite = panel()
    group = {s: family for family, items in RESERVED.items() for s in items}
    for n, pin in PINS.items():
        case = controls[n]
        obj = {
            "project": pin["repo"],
            "commit": pin["sha"],
            "ops": OPERATIONS[n],
            "brief": TASKS[n]["request"],
            "example": TASKS[n]["public"],
            "public": TASKS[n]["expected"],
            "upstream": list(tests[n]["tests"].values()).count("passed"),
            "key": [r["fresh"] for r in case["probe"]["expected"]],
            "answers": case["reserved"]["expected"],
            "plans": selection["plans"][n],
            "sessions": [],
        }
        for k, t in sorted(rows.items()):
            if t["job"] != n:
                continue
            gate = selection["gates"][k]
            sha = gate["patch"]
            item = {
                "key": k,
                "diff": t["diff"],
                "files": list(t["changes"]),
                "status": t["status"],
                "seconds": t["seconds"],
                "usage": t["usage"],
                "gate": gate,
            }
            if sha:
                audit = read(folder / "audit" / (sha + ".json"))
                raw = selection["observations"][sha]
                item.update(
                    {
                        "identity": identity[sha],
                        "controls": {
                            kind: {
                                "first": r["reserved"]["first"],
                                "indices": r["reserved"]["misses"],
                                "probes": r["fresh"]["misses"],
                            }
                            for kind, r in calibration[sha].items()
                        },
                        "identity_ok": k not in result["secondary_identity_mismatches"],
                        "probes": raw,
                        "correct": {
                            side: [
                                digest(a) == digest({"value": b})
                                for a, b in zip(arm, obj["key"], strict=True)
                            ]
                            for side, arm in raw.items()
                        },
                        "misses": {
                            i: audit["outcomes"][i] for i in observed[sha]["misses"]
                        },
                        "failed": observed[sha]["failed"],
                    }
                )
            obj["sessions"].append(item)
        tasks[n] = obj
    return {
        "tasks": tasks,
        "transfer": verify_transfer(),
        "faults": FAULTS,
        "stats": {
            mode: {k: v for k, v in record.items() if k != "by_repository"}
            for mode, record in result["comparisons"].items()
        },
        "multi": result["multifile"],
        "methods": METHODS,
        "probes": [s for s, _, _ in suite["probe"]],
        "cases": [
            [s, k, top, group[s], compile_log(s, k)[0]]
            for s, k, top in suite["reserved"]
        ],
    }


def render():
    data = pack(ROOT / "records")
    embedded = json.dumps(
        data, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    return (ROOT / "explorer.template").read_text().replace("__STUDY__", embedded)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    path = ROOT / "index.html"
    page = render()
    if not args.check:
        path.write_text(page)
    require(path.read_text() == page, "explorer drift")
    print("Offline explorer verified.")
