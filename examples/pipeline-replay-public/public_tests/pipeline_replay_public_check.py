"""Black-box checker. Exit 1 requires a completed, structured behavioral verdict."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from cases import NAMES, cases

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = Path(os.environ.get("FOUNDRY_WORKSPACE", ROOT / "workspace")).resolve()


def sorted_object(pairs):
    keys = [key for key, _ in pairs]
    if keys != sorted(set(keys)):
        raise ValueError("keys must be sorted and unique")
    return dict(pairs)


def difference(expected, actual, path=""):
    if type(expected) is type(actual):
        if isinstance(expected, dict) and expected.keys() == actual.keys():
            for key in expected:
                delta = difference(expected[key], actual[key], f"{path}.{key}")
                if delta:
                    return delta
            return None
        if isinstance(expected, list):
            for i, (left, right) in enumerate(zip(expected, actual)):
                delta = difference(left, right, f"{path}[{i}]")
                if delta:
                    return delta
            return difference(len(expected), len(actual), path + ".length")
        if expected == actual:
            return None
    return {"path": path, "expected": expected, "observed": actual}


def invoke(streams):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        output = root / "output"
        cmd = [sys.executable, "-B", str(WORKSPACE / "pipeline_replay.py")]
        for i, stream in enumerate(streams):
            path = root / f"{i}.ndjson"
            path.write_text(
                "".join(json.dumps(r, sort_keys=True) + "\n" for r in stream),
                encoding="utf8",
            )
            cmd.extend(["--input", str(path)])
        cmd.extend(["--output", str(output)])
        env = {"HOME": folder, "PATH": os.defpath, "TMPDIR": folder, "TZ": "UTC"}
        with (root / "stderr").open("wb") as errors:
            result = subprocess.run(
                cmd,
                check=False,
                cwd=WORKSPACE,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=errors,
                timeout=5,
            )
        if result.returncode:
            with (root / "stderr").open("rb") as errors:
                raise RuntimeError(
                    f"candidate exited {result.returncode}: {errors.read(500)!r}"
                )
        raw = {}
        for name in NAMES:
            path = output / (name + ".jsonl")
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
                raise RuntimeError(f"missing or invalid artifact {name}")
            raw[name] = path.read_bytes()
        return raw


def invoice_impact(case, rows):
    """Lead with the actual monetary change even when row order or counts differ."""
    account = "acct_new" if case.name == "new_account" else "acct_orion"

    def subtotal(records):
        matches = [
            r.get("subtotal_cents")
            for r in records
            if isinstance(r, dict)
            and r.get("account_id") == account
            and r.get("bill_date") == "2026-02-02"
        ]
        return matches[0] if len(matches) == 1 else matches

    return difference(
        subtotal(case.gold["invoice"]),
        subtotal(rows),
        f"invoice[{account},2026-02-02].subtotal_cents",
    )


def assess(case):
    # Reverse file order AND row order. Compare bytes across runs of the same
    # candidate, but compare typed values across different implementations.
    results = []
    first = invoke(case.streams)
    other = invoke([list(reversed(s)) for s in reversed(case.streams)])
    for name in NAMES:
        try:
            rows = [
                json.loads(
                    s, object_pairs_hook=sorted_object, parse_constant=invalid_number
                )
                for s in first[name].decode("utf8").splitlines()
            ]
            delta = difference(case.gold[name], rows, name)
            if delta and name == "invoice":
                delta = invoice_impact(case, rows) or delta
        except (ValueError, UnicodeError) as error:
            delta = {
                "path": name,
                "expected": "well-formed sorted JSONL",
                "observed": str(error),
            }
        results.append(
            {"id": case.name + "." + name, "rule": case.rule, "difference": delta}
        )
        results.append(
            {
                "id": case.name + "." + name + "_stable",
                "rule": "Reordering files and rows preserves bytes.",
                "difference": None
                if first[name] == other[name]
                else {"path": name, "expected": "stable", "observed": "changed"},
            }
        )
    return results


def invalid_number(value):
    raise ValueError(f"non-finite value {value}")


def grade():
    checks = [item for case in cases() for item in assess(case)]
    return {"format": "foundry-v1", "checks": checks}


if __name__ == "__main__":
    report = grade()
    print(json.dumps(report, allow_nan=False))
    sys.exit(int(any(c["difference"] for c in report["checks"])))
