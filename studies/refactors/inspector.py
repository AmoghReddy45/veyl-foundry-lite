"""Self-contained local report. Embed untrusted text only in escaped JSON."""

from evaluate import evidence
import argparse
import json
import csv

from parents import ROOT, PINS, read, require
from corpus import panel
from run_trial import TASKS
from summarize import check

NAMES = {
    "sqlparse": "SQL aliases",
    "parso": "Python bindings",
    "markdown_it": "Markdown references",
    "pygments": "JavaScript properties",
    "jinja2": "Jinja template inputs",
    "tinycss2": "CSS classes",
    "dotenv": "Environment variables",
    "tomlkit": "TOML paths",
    "yaml": "YAML job keys",
    "jmespath": "JMESPath fields",
}
METHODS = {
    "visible": "Visible example",
    "upstream": "Upstream tests",
    "coherence": "Plan consistency",
    "simple": "First probe",
    "longest": "Longest probe",
    "disagreement": "Disagreement",
    **{"random_" + str(i): "Random · " + str(i) for i in range(1, 6)},
    "all_six": "All six",
}


def pack():
    base = ROOT / "records"
    summary = check(base)
    meta, selection, details = evidence(base)
    with (base / "paired.csv").open() as f:
        pairs = {v["case"]: v for v in csv.DictReader(f)}
    secondary = read(base / "secondary.json")
    clients = {}
    cases = panel()
    roster = read(ROOT / "parents.json")
    for n, pin in PINS.items():
        clients[n] = {
            **pin,
            "label": NAMES[n],
            "brief": TASKS[n]["request"],
            "example": TASKS[n]["public"],
            "public": TASKS[n]["expected"],
            "tests": list(roster[n]["tests"].values()).count("passed"),
            "cases": cases[n]["probe"] + cases[n]["reserved"],
            "choice": selection["plans"][n],
            "attempts": [],
        }
        for k, row in meta.items():
            if row["job"] != n:
                continue
            g = selection["gates"][k]
            h = g["patch"]
            item = {
                "id": k,
                "gate": g["status"],
                "files": list(row["changes"]),
                "diff": row["diff"],
                "seconds": row["seconds"],
                "status": row["status"],
                "visible": g["visible"],
                "sha": h,
            }
            if h:
                probes = selection["observations"][h]
                raw = read(base / "audit" / (h + ".json"))["outcomes"]
                from parents import digest

                item.update(
                    {
                        "missed": {
                            i: v
                            for i, v in enumerate(probes + raw)
                            if digest(v) != digest(clients[n]["cases"][i]["answer"])
                        },
                        "projection": secondary[h],
                        "approvals": pairs[k],
                        "failed": details[h]["failed"],
                    }
                )
            clients[n]["attempts"].append(item)
    return {
        "clients": clients,
        "analysis": summary["analysis"],
        "strategies": list(METHODS.items()),
        "distinct": summary["distinct"],
        "runs": summary["executed"],
        "default": summary["default"],
    }


def render():
    data = json.dumps(
        pack(),
        sort_keys=True,
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return (
        (ROOT / "inspector.template")
        .read_text()
        .replace("__DATA__", data.replace("<", "\\u003c"))
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    text = render()
    path = ROOT / "index.html"
    if not a.check:
        path.write_text(text)
    require(path.read_text() == text, "inspector drift")
    print("Verified offline report.")
