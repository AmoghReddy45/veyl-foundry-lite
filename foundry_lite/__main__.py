from __future__ import annotations

import argparse
import sys

import yaml

from .export import export_eval
from .runner import execute_task, regrade, replay
from .schema import load_task


def dispatch(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="foundry-lite")
    subparsers = parser.add_subparsers(dest="action", required=True)

    execute_parser = subparsers.add_parser("run")
    execute_parser.add_argument("--task", required=True)
    execute_parser.add_argument(
        "--output", help="a new directory (defaults to a unique path under out/)"
    )
    execute_parser.add_argument("--timeout", type=int, default=60)
    execute_parser.add_argument("--command", dest="agent_command")
    execute_parser.add_argument("--expect-fail", action="store_true")
    execute_parser.add_argument("--use-public-solution", action="store_true")

    replay_parser = subparsers.add_parser("replay")
    replay_parser.add_argument("--run", required=True)

    subparsers.add_parser("regrade").add_argument("--run", required=True)

    export_parser = subparsers.add_parser("export")
    export_parser.add_argument("--task", required=True)
    export_parser.add_argument("--output", required=True)

    compare_parser = subparsers.add_parser(
        "compare", help="compare two strategies on paired audit observations"
    )
    compare_parser.add_argument("csv", help="one row per eligible submission")
    compare_parser.add_argument("--baseline", required=True, help="baseline approval column")
    compare_parser.add_argument("--candidate", required=True, help="alternative approval column")
    compare_parser.add_argument("--json", action="store_true", help="machine-readable summary")

    args = parser.parse_args(argv)
    if args.action == "compare":
        from .paired import compare, show

        print(show(compare(args.csv, args.baseline, args.candidate), args.json))
        return 0
    if args.action == "run":
        task = load_task(args.task)
        result = execute_task(
            task,
            args.output,
            command=args.agent_command,
            timeout=args.timeout,
            expect_fail=args.expect_fail,
            use_public_solution=args.use_public_solution,
        )
        print(
            f"{result.status.upper()} · {len(result.checks)} checks · {result.session_dir}"
        )
        if result.status == "error":
            for event in result.events:
                if event.get("stderr_tail"):
                    print(event["stderr_tail"], file=sys.stderr)
                if event["type"] == "execution.error":
                    print(event["message"], file=sys.stderr)
            return 2
        failures = [c for c in result.checks if c["difference"]]
        if failures:
            first = failures[0]
            print(f"{len(failures)} differences · {first['id']} · {first['rule']}")
            print(first["difference"])
        if args.expect_fail:
            if result.expected_failure:
                print(f"Expected rejection confirmed · {task.expected_failure}")
                return 0
            print("Expected assertion did not fail.", file=sys.stderr)
            return 1
        return 0 if result.passed else 1
    if args.action == "regrade":
        print(regrade(args.run))
        return 0
    if args.action == "replay":
        print(replay(args.run), end="")
        return 0
    if args.action == "export":
        export_eval(load_task(args.task), args.output)
        print(f"Wrote {args.output}")
        return 0
    raise AssertionError(args.action)


def main(argv=None):
    try:
        return dispatch(argv)
    except (ValueError, OSError, yaml.YAMLError) as exc:
        print(f"foundry-lite: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
