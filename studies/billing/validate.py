"""Regenerate paired verdicts from the original checker and the revised contract."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TASK = HERE.parents[1] / "examples/pipeline-replay-public"
FAULTS = [
    ("future_plan", ' and row["effective_at"] <= when', "", "move_start"),
    (
        "overwrite_line",
        'bucket["gross_cents"] +=',
        'bucket["gross_cents"] =',
        "same_line",
    ),
    (
        "merge_dates",
        'key = (row["account_id"], row["bill_date"])',
        'key = row["account_id"]',
        "next_day",
    ),
    ("wrong_default", 'return "starter"', 'return "growth"', "new_account"),
    ("cap_duplicates", "len(variants) - 1", "min(1, len(variants) - 1)", "third_copy"),
    ("skip_corrections", "sorted(corrections, key=", "sorted([], key=", "original"),
    ("keep_deleted", "usage.pop(target_id)", "pass", "original"),
    (
        "bill_on_arrival",
        'date = bill_day(row["event_time"])',
        'date = bill_day(row["arrived_at"])',
        "original",
    ),
]
ALTERNATIVES = [
    (
        "spaces",
        "handle.write(stable_json(row)",
        "handle.write(json.dumps(row, sort_keys=True)",
    ),
    ("sum_in_reverse", "for row in ledger:", "for row in reversed(ledger):"),
]


# A failing checker or a rejection on an unrelated assertion is not a successful probe.
def compare(source, workspace):
    (workspace / "pipeline_replay.py").write_text(source)

    def invoke(script):
        return subprocess.run(
            [sys.executable, "-B", str(TASK / "public_tests" / script)],
            env={
                "PATH": os.defpath,
                "HOME": str(workspace),
                "FOUNDRY_WORKSPACE": str(workspace),
            },
            cwd=workspace,
            timeout=40,
            check=False,
            capture_output=True,
            text=True,
        )

    old = invoke("baseline.py")
    if (
        "Ran 3 tests" not in old.stderr
        or "ERROR" in old.stderr
        or (old.returncode and "AssertionError" not in old.stderr)
    ):
        raise RuntimeError(old.stderr)
    new = invoke("pipeline_replay_public_check.py")
    if new.returncode not in (0, 1) or not new.stdout:
        raise RuntimeError(new.stderr)
    checks = json.loads(new.stdout)["checks"]
    if len({c["id"] for c in checks}) != 60:
        raise ValueError("Incomplete coverage")
    failures = {c["id"]: c for c in checks if c["difference"]}
    if new.returncode != int(bool(failures)):
        raise ValueError("Inconsistent report")
    return old.returncode == 0, failures


def validate():
    reference = (TASK / "public_solution/pipeline_replay.py").read_text()
    variants = {"reference": reference}
    for name, before, after, *_ in FAULTS + ALTERNATIVES:
        if reference.count(before) != 1:
            raise ValueError(f"Ambiguous edit {name}")
        variants[name] = reference.replace(before, after)
    expected = {
        "future_plan": (236, 136),
        "overwrite_line": (143, 43),
        "merge_dates": (136, 143),
        "wrong_default": (14, 7),
        "cap_duplicates": (2, 1),
        "skip_corrections": (136, 160),
        "keep_deleted": (136, 226),
        "bill_on_arrival": (136, 100),
    }
    witness = {name: case for name, _, _, case in FAULTS}
    results = {}
    for name, source in variants.items():
        with TemporaryDirectory() as folder:
            baseline, failures = compare(source, Path(folder))
        row = {
            "baseline_pass": baseline,
            "revised_pass": not failures,
            "failed_checks": sorted(failures),
        }
        if name in witness:
            artifact = "audit" if name == "cap_duplicates" else "invoice"
            key = witness[name] + "." + artifact
            proof = failures.get(key, {})
            delta = proof.get("difference", {})
            if (delta.get("expected"), delta.get("observed")) != expected[name]:
                raise ValueError(
                    f"{name} missing the predicted failure at {key}: {delta}"
                )
            row["witness"] = proof
        elif failures:
            raise ValueError(f"Valid control rejected: {row}")
        results[name] = row
        print(
            f"{name:20} {'pass' if baseline else 'fail'} → {'fail' if failures else 'pass'}"
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="replace the recorded matrix after validation",
    )
    args = parser.parse_args()
    path = HERE / "results.json"
    rows = validate()
    if args.write:
        path.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
    elif json.loads(path.read_text()) != rows:
        raise SystemExit("Results differ from the recorded matrix")
    print(
        "All eight defects have the predicted witness. All three valid controls pass."
    )
