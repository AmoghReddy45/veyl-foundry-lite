"""Rebuild the pinned Moov experiment. No import-time network or model calls."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "cc95789cb2cbe478ad48010c496f66805eab574c"
TREE = "f418eb86d2b268c5a2b778188adbdb1fd2b9db84"
URL = "https://github.com/moov-io/ach.git"
GO = "go1.26.4"
GOFLAGS = ["-mod=readonly", "-count=1", "-p=32", "-json"]
LOAN = "shared-LoanDebit"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def command(root, *cmd, **kw):
    return subprocess.run(
        cmd, cwd=root, check=True, timeout=600, stdout=subprocess.PIPE, **kw
    ).stdout


def prepare(repo, root, offline):
    """Export only the pinned Git object. No working-tree changes or dependency updates."""
    if not repo:
        require(not offline, "--offline needs --repo with the pinned commit")
        repo = root.parent / "objects"
        command(root.parent, "git", "init", "-q", str(repo))
        command(repo, "git", "fetch", "--quiet", "--depth=1", URL, PIN)
    require(
        command(repo, "git", "rev-parse", PIN + "^{tree}").decode().strip() == TREE,
        "wrong source tree",
    )
    data = command(repo, "git", "archive", "--format=tar", PIN)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for entry in archive:
            path = Path(entry.name)
            require(
                not path.is_absolute()
                and ".." not in path.parts
                and (entry.isdir() or entry.isfile()),
                "unexpected archive entry",
            )
        archive.extractall(root, filter="data")
    if not offline:
        command(root, "go", "mod", "download")
    os.environ["GOPROXY"] = "off"
    command(root, "go", "mod", "verify")
    for name in ("go.mod", "go.sum"):
        require(
            (root / name).read_bytes() == command(repo, "git", "show", f"{PIN}:{name}"),
            "module lock changed",
        )
    packages = (
        command(
            root,
            "go",
            "list",
            "-mod=readonly",
            "-f",
            "{{.ImportPath}} {{if or .TestGoFiles .XTestGoFiles}}test{{else}}empty{{end}}",
            "./...",
        )
        .decode()
        .splitlines()
    )
    kinds = dict(line.split() for line in packages)
    require(
        len(kinds) == 80 and list(kinds.values()).count("test") == 71,
        "unexpected package roster",
    )
    return kinds


def inventory():
    with (HERE / "historical.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    keys = {(r["site"], r["code"]) for r in rows}
    codes = {
        account + kind + side
        for account in ("Checking", "Savings", "GL", "Loan")
        for kind in ("", "ReturnNOC")
        for side in ("Credit", "Debit")
    }
    require(
        len(rows) == 32
        and keys == {(site, c) for site in ("shared", "iat") for c in codes},
        "incomplete mutation inventory",
    )
    require(
        all(
            r["code"].lower().endswith(r["side"])
            and r["side"] in {"credit", "debit"}
            and r["upstream"] in {"caught", "survived"}
            for r in rows
        ),
        "invalid site",
    )
    return rows


def mutate(text, function, code):
    """Delete one standalone identifier and its delimiter within one Go function."""
    require(text.count(function) == 1, f"ambiguous function {function}")
    start = text.index(function)
    end = text.index("\n}", start)
    body = text[start:end]
    expression = r"\b" + re.escape(code) + r"\b"
    require(len(re.findall(expression, body)) == 1, f"expected one {code}")
    # For a final identifier, remove the preceding comma instead.
    new, n = re.subn(expression + r", ?|, " + expression + r"(?=:)", "", body)
    require(n == 1, f"could not omit {code}")
    return text[:start] + new + text[end:]


def patch(root, name):
    command(
        root,
        "git",
        "apply",
        "--whitespace=nowarn",
        str(HERE / "patches" / (name + ".diff")),
    )


def materialize(source, work, name, row):
    shutil.copytree(source, work)
    if row is None:
        if name != "upstream":
            patch(work, name)
        return
    if row["site"] == "shared":
        patch(work, "trial-2")
        filename = "batch.go"
        function = "func is" + row["side"].title() + "TransactionCode("
    else:
        filename = "iatBatch.go"
        function = "func (iatBatch *IATBatch) calculateBatchAmounts("
    path = work / filename
    path.write_text(mutate(path.read_text(), function, row["code"]))
    if name == LOAN:
        with tempfile.TemporaryDirectory() as tmp:
            archived = Path(tmp)
            for file in ("batch.go", "iatBatch.go"):
                shutil.copyfile(source / file, archived / file)
            patch(archived, "loan-debit")
            require(
                all(
                    (archived / f).read_bytes() == (work / f).read_bytes()
                    for f in ("batch.go", "iatBatch.go")
                ),
                "regenerated LoanDebit variant differs from archived patch",
            )


def test(root, directory, kind, packages):
    cmd = ["go", "test", *GOFLAGS]
    if kind == "upstream":
        cmd += ["./..."]
    else:
        cmd += ["-run", "^TestFoundry", "."]
    path = directory / (kind + ".jsonl")
    with path.open("wb") as out, (directory / (kind + ".stderr")).open("wb") as err:
        rc = subprocess.run(
            cmd, check=False, cwd=root, stdout=out, stderr=err, timeout=600
        ).returncode
    return analyze(path, kind, packages, rc)


def analyze(path, kind, packages, rc):
    events = [json.loads(s) for s in path.read_bytes().splitlines()]
    require(
        rc in (0, 1)
        and not any(
            e.get("FailedBuild") or e.get("Action") == "build-fail" for e in events
        ),
        f"tool failure in {path}",
    )
    terminal = [e for e in events if e["Action"] in {"pass", "fail", "skip"}]
    ends = {e["Package"]: e["Action"] for e in terminal if not e.get("Test")}
    failed = sorted(
        {
            e["Package"] + "::" + e["Test"]
            for e in terminal
            if e.get("Test") and e["Action"] == "fail"
        }
    )
    # Some upstream examples call log.Fatal on a balance error. Go then
    # reports a package failure without a terminal test event.
    fatal = {}
    if kind == "upstream":
        for pkg, status in ends.items():
            if status != "fail" or any(f.startswith(pkg + "::") for f in failed):
                continue
            lines = [e.get("Output", "") for e in events if e.get("Package") == pkg]
            diagnostic = next(
                (
                    re.search(
                        r"Total(?:Credit|Debit)EntryDollarAmount calculated 0 is out-of-balance with batch control [0-9]+",
                        s,
                    )
                    for s in lines
                    if "calculated 0 is out-of-balance with batch control" in s
                ),
                None,
            )
            require(
                diagnostic is not None, f"unclassified failed package {pkg} in {path}"
            )
            fatal[pkg] = diagnostic.group()
    require(
        bool(failed or fatal) == bool(rc) and bool(rc) == ("fail" in ends.values()),
        f"missing test verdict {path}",
    )
    if kind == "upstream":
        require(
            set(ends) == set(packages)
            and all(
                (action == "skip") == (packages[pkg] == "empty")
                for pkg, action in ends.items()
            ),
            f"wrong package coverage {path}",
        )
        require(
            all(
                pkg in fatal or any(f.startswith(pkg + "::") for f in failed)
                for pkg, a in ends.items()
                if a == "fail"
            ),
            f"package failed without failing test {path}",
        )
        return {
            "failed_tests": failed,
            "fatal_packages": fatal,
            "passed_packages": list(ends.values()).count("pass"),
            "verdict": "caught" if rc else "survived",
        }
    leaves = [e for e in terminal if e.get("Test") and e["Test"] != "TestFoundryTotals"]
    expected_tests = {
        f"TestFoundryTotals/{site}/{row['code']}"
        for row in inventory()
        if row["site"] == "shared"
        for site in ("domestic", "iat")
    } | {"TestFoundryReversal"}
    require(
        set(ends) == {"github.com/moov-io/ach"}
        and len(leaves) == 33
        and {e["Test"] for e in leaves} == expected_tests
        and all(e["Action"] != "skip" for e in leaves),
        f"missing focused checks {path}",
    )
    messages = [
        e["Output"].split(": ", 1)[-1].strip()
        for e in events
        if e.get("Action") == "output" and "foundry_test.go:" in e["Output"]
    ]
    return {
        "failures": sorted(e["Test"] for e in leaves if e["Action"] == "fail"),
        "observations": messages,
    }


def validate(row, name, normal, focused):
    expected = []
    if row:
        sites = ["iat", "domestic"] if row["site"] == "shared" else ["iat"]
        expected = [f"TestFoundryTotals/{site}/{row['code']}" for site in sites]
        if name in (LOAN, "shared-LoanCredit"):
            expected.append("TestFoundryReversal")
        require(normal["verdict"] == row["upstream"], f"historical mismatch for {name}")
    else:
        require(normal["verdict"] == "survived", f"control failed {name}")
    require(
        focused["failures"] == sorted(expected),
        f"unexpected focused results for {name}: {focused}",
    )
    messages = focused["observations"]
    if name == "shared-LoanCredit":
        # A credit-side omission prevents loading the input, before reversal.
        require(
            any(
                "TotalCreditEntryDollarAmount calculated 0 is out-of-balance with batch control 100000000"
                in m
                for m in messages
            ),
            "expected credit input imbalance",
        )
    else:
        require(
            "code=55 amount=100000000 control_debit=100000000 control_credit=0"
            in messages,
            "unexpected entry",
        )
    if name == LOAN:
        require(
            any(
                "TotalDebitEntryDollarAmount calculated 0 is out-of-balance with batch control 100000000"
                in m
                for m in messages
            ),
            "wrong reversal failure",
        )
    totals = [m for m in messages if m.startswith("valid totals rejected")]
    require(
        len(totals) == sum("Totals/" in e for e in expected)
        and all(
            m.endswith(
                f"Total{row['side'].title()}EntryDollarAmount calculated 0 "
                "is out-of-balance with batch control 173"
            )
            for m in totals
        ),
        "unexpected totals failure",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        type=Path,
        help="local Moov Git repository containing the pinned commit",
    )
    parser.add_argument(
        "--offline", action="store_true", help="use only cached Go modules and --repo"
    )
    parser.add_argument("--out", type=Path, required=True, help="new results directory")
    parser.add_argument("--full", action="store_true", help="run all 36 comparisons")
    args = parser.parse_args()
    os.environ.update(
        GOENV="off",
        GOFLAGS="",
        GOTOOLCHAIN="local",
        GOWORK="off",
        TZ="UTC",
        GOTELEMETRY="off",
    )
    if args.offline:
        os.environ["GOPROXY"] = "off"
    version = command(HERE, "go", "version").decode().strip()
    require(version.split()[2] == GO, f"install {GO}, found {version}")
    args.out.mkdir(parents=True, exist_ok=False)
    rows = inventory()
    plan = {name: None for name in ("upstream", "trial-2", "trial-1", "trial-3")}
    plan.update({r["site"] + "-" + r["code"]: r for r in rows})
    if not args.full:
        plan = {k: plan[k] for k in ("upstream", "trial-2", LOAN)}
    disagreements = []
    report = {"commit": PIN, "go": version, "full": args.full, "runs": {}}
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "src"
        packages = prepare(args.repo, source, args.offline)
        report["packages"] = packages
        for name, row in plan.items():
            directory = args.out / name
            directory.mkdir()
            with tempfile.TemporaryDirectory() as temp:
                work = Path(temp) / "candidate"
                materialize(source, work, name, row)
                files = {
                    f: digest((work / f).read_bytes())
                    for f in ("batch.go", "iatBatch.go")
                }
                normal = test(work, directory, "upstream", packages)
                shutil.copyfile(HERE / "invariants_test.go", work / "foundry_test.go")
                focused = test(work, directory, "focused", packages)
                result = {"source": files, "ordinary": normal, "focused": focused}
                save(directory / "result.json", result)
                try:
                    validate(row, name, normal, focused)
                except ValueError as exc:
                    disagreements.append(str(exc))
                report["runs"][name] = result
                print(
                    f"{name:32} {normal['passed_packages']:2}/71 packages green    {len(focused['failures'])} focused failures",
                    flush=True,
                )
    save(args.out / "results.json", report)
    require(not disagreements, "\n".join(disagreements))
    print(f"Verified {len(plan)} candidates. Evidence in {args.out}")


if __name__ == "__main__":
    main()
