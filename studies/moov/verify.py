"""Verify recorded decisions offline, or compare a new full run including raw Go events."""

import argparse
import json
import re
from pathlib import Path

if __package__:
    from . import reproduce as bench
else:
    import reproduce as bench

HERE = Path(__file__).resolve().parent


def verify(report, raw=None):
    require = bench.require
    require(
        report["commit"] == bench.PIN and report["go"].split()[2] == bench.GO,
        "revision mismatch",
    )
    rows = bench.inventory()
    full = report["full"]
    require(type(full) is bool, "invalid scope")
    cases = {"upstream": None, "trial-2": None}
    if full:
        cases.update({"trial-1": None, "trial-3": None})
    for row in rows:
        name = row["site"] + "-" + row["code"]
        if full or name == bench.LOAN:
            cases[name] = row
    runs = report["runs"]
    require(set(runs) == set(cases), "missing or unexpected candidates")
    packages = report["packages"]
    require(
        len(packages) == 80
        and list(packages.values()).count("test") == 71
        and list(packages.values()).count("empty") == 9,
        "wrong package inventory",
    )
    seen = set()
    differences = []
    for name, row in cases.items():
        run = runs[name]
        files = run["source"]
        require(
            set(files) == {"batch.go", "iatBatch.go"}
            and all(re.fullmatch("[0-9a-f]{64}", v) for v in files.values()),
            f"invalid source digests for {name}",
        )
        fingerprint = tuple(sorted(files.items()))
        require(fingerprint not in seen, f"duplicated source pair at {name}")
        seen.add(fingerprint)
        if row:
            base, unchanged = (
                ("trial-2", "iatBatch.go")
                if row["site"] == "shared"
                else ("upstream", "batch.go")
            )
            require(
                files[unchanged] == runs[base]["source"][unchanged],
                f"off-target edit at {name}",
            )
        normal = run["ordinary"]
        focused = run["focused"]
        failed = {x.split("::")[0] for x in normal["failed_tests"]} | set(
            normal["fatal_packages"]
        )
        require(
            all(packages.get(p) == "test" for p in failed),
            f"unrecognized failure {name}",
        )
        require(
            normal["passed_packages"] == 71 - len(failed), f"package arithmetic {name}"
        )
        require(
            normal["verdict"] == ("caught" if failed else "survived"),
            f"package verdict {name}",
        )
        bench.validate(row, name, normal, focused)
        if row and normal["passed_packages"] != int(row["green_packages"]):
            differences.append(
                f"{name}: archived {row['green_packages']}, replay {normal['passed_packages']}"
            )
        if raw:
            folder = raw / name
            require(
                json.loads((folder / "result.json").read_text()) == run,
                f"report mismatch {name}",
            )
            for kind, summary, rejected in [
                ("upstream", normal, failed),
                ("focused", focused, focused["failures"]),
            ]:
                path = folder / (kind + ".jsonl")
                actual = bench.analyze(path, kind, packages, int(bool(rejected)))
                require(actual == summary, f"raw events disagree at {name}/{kind}")
    for site in ("shared", "iat"):
        values = [runs[k] for k, r in cases.items() if r and r["site"] == site]
        if values:
            missed = sum(r["ordinary"]["verdict"] == "survived" for r in values)
            caught = sum(bool(r["focused"]["failures"]) for r in values)
            print(
                f"{site:7}  upstream missed {missed}/{len(values)}    Foundry caught {caught}/{len(values)}"
            )
    for diff in differences:
        print("Package-count difference · " + diff)
    print(f"{len(cases)} decisions match the pinned expectations.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run", type=Path, help="also validate the raw Go event files of a new run"
    )
    args = parser.parse_args()
    report = json.loads((HERE / "results.json").read_text())
    bench.require(report["full"] is True, "expected full recorded evidence")
    verify(report)
    if args.run:
        fresh = json.loads((args.run / "results.json").read_text())
        verify(fresh, args.run)
        bench.require(report["packages"] == fresh["packages"], "package roster drift")
        for name, run in fresh["runs"].items():
            prior = report["runs"][name]
            bench.require(run["source"] == prior["source"], f"source differs at {name}")
            if run["ordinary"] != prior["ordinary"]:
                print(f"Upstream test detail changed for {name}. Inspect result.json.")
        print(
            "Raw events agree with the fresh report. Compared source digests and outcomes."
        )


if __name__ == "__main__":
    main()
