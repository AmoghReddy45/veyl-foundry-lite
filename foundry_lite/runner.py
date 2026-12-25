"""Trusted local runs with immutable-by-default paths and replayable evidence."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timezone
from pathlib import Path

from .schema import PublicTask, load_task


@dataclass(frozen=True)
class LiteRunResult:
    session_dir: Path
    status: str
    expected_failure: bool
    events: list[dict]
    checks: list[dict]

    @property
    def passed(self):
        return self.status == "pass"


def snapshot(folder):
    result = {}
    for file in sorted(folder.rglob("*")):
        if file.is_symlink() or not (file.is_dir() or file.is_file()):
            raise ValueError(f"Unsupported snapshot entry {file}")
        if file.is_file():
            with file.open("rb") as stream:
                result[file.relative_to(folder).as_posix()] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    return result


def new_session(task, output):
    path = (
        Path(output)
        if output is not None
        else Path("out") / ("run-" + uuid.uuid4().hex[:12])
    )
    if path.is_symlink() or path.name == "latest":
        raise ValueError("Use a fresh run directory, not latest or a symlink")
    path = path.resolve()
    if path.is_relative_to(task.root) or task.root.is_relative_to(path):
        raise ValueError("Output and task must be disjoint")
    path.mkdir(parents=True, exist_ok=False)
    return path


def launch(command, cwd, workspace, timeout, *, checker):
    env = {
        "PATH": str(Path(sys.executable).parent)
        + os.pathsep
        + os.environ.get("PATH", os.defpath),
        "PYTHONDONTWRITEBYTECODE": "1",
        "FOUNDRY_WORKSPACE": str(workspace),
    }
    if checker:
        env["VEYL_PUBLIC_TASK_ROOT"] = str(cwd)
    with (
        tempfile.TemporaryDirectory() as home,
        tempfile.TemporaryFile() as stdout,
        tempfile.TemporaryFile() as stderr,
    ):
        env.update(HOME=home, TMPDIR=home)
        proc = subprocess.Popen(
            command,
            shell=True,
            cwd=cwd,
            env=env,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
        )
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise ValueError(f"timeout after {timeout}s") from None
        if stdout.tell() > 1_000_000 or stderr.tell() > 1_000_000:
            raise ValueError("process output exceeds 1 MB per stream")
        stdout.seek(0)
        stderr.seek(0)
        return (
            code,
            stdout.read().decode(errors="replace"),
            stderr.read().decode(errors="replace"),
        )


def parse_report(raw, code):
    report = json.loads(raw)
    if (
        not isinstance(report, dict)
        or report.get("format") != "foundry-v1"
        or not isinstance(report.get("checks"), list)
        or not report["checks"]
    ):
        raise ValueError("missing structured checks")
    rows = report["checks"]
    for item in rows:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("id"), str)
            or not item["id"].strip()
            or not isinstance(item.get("rule"), str)
            or "difference" not in item
        ):
            raise ValueError("malformed check")
        diff = item["difference"]
        if diff is not None and (
            not isinstance(diff, dict)
            or not {"expected", "observed", "path"} <= diff.keys()
        ):
            raise ValueError("malformed difference")
    if code != int(any(row["difference"] is not None for row in rows)):
        raise ValueError("inconsistent checker status")
    return rows


def grade(task, workspace, emit, timeout):
    rows = []
    for command in task.public_checks:
        emit("check.start", command=command)
        code, raw, err = launch(command, task.root, workspace, timeout, checker=True)
        emit(
            "check.finish",
            returncode=code,
            stderr_tail=err[-1200:],
            stdout_tail=raw[-1200:] if task.check_format == "exit" else "",
        )
        if task.check_format == "foundry-v1":
            rows.extend(parse_report(raw, code))
        elif code != 0:
            raise ValueError(f"unstructured check exited {code}")
    if task.check_format == "foundry-v1" and (
        len(rows) != task.check_count or len({c["id"] for c in rows}) != len(rows)
    ):
        raise ValueError("incomplete or duplicate checks")
    failed = {row["id"] for row in rows if row["difference"] is not None}
    matched = any(
        c["id"] == task.expected_failure
        and c["difference"] is not None
        and (
            task.expected_difference is None
            or json.dumps(c["difference"], sort_keys=True)
            == json.dumps(task.expected_difference, sort_keys=True)
        )
        for c in rows
    )
    return ("reject" if failed else "pass"), rows, matched


def execute_task(
    task: PublicTask,
    output=None,
    *,
    command=None,
    expect_fail=False,
    use_public_solution=False,
    timeout=60,
):
    if expect_fail and not task.expected_failure:
        raise ValueError("task does not declare an expected failing assertion")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    session = new_session(task, output)
    workspace = session / "workspace"
    events = []

    def emit(kind, **fields):
        events.append({"ts": datetime.now(UTC).isoformat(), "type": kind, **fields})

    emit("session.start", task_id=task.task_id)
    status = "error"
    rows = []
    matched = False
    inputs = {}
    try:
        snapshot(task.root)
        shutil.copytree(
            task.root,
            session / "task",
            ignore=shutil.ignore_patterns("__pycache__", ".git", ".venv"),
        )
        frozen = load_task(session / "task" / task.filename)
        inputs = snapshot(frozen.root)
        shutil.copytree(frozen.workspace_dir, workspace)
        if use_public_solution:
            if not frozen.public_solution:
                raise ValueError("no public solution")
            shutil.copyfile(
                frozen.root / frozen.public_solution, workspace / frozen.solution_target
            )
            emit("solution.applied", source=frozen.public_solution)
        if command:
            emit("command.start", command=command)
            code, out, err = launch(
                command, workspace, workspace, timeout, checker=False
            )
            emit(
                "command.finish",
                returncode=code,
                stdout_tail=out[-1200:],
                stderr_tail=err[-1200:],
            )
            if code:
                raise ValueError(f"command exited {code}")
        candidate = snapshot(workspace)
        if snapshot(frozen.root) != inputs:
            raise ValueError("task changed before grading")
        outcome, rows, matched = grade(frozen, workspace, emit, timeout)
        if snapshot(frozen.root) != inputs or snapshot(workspace) != candidate:
            raise ValueError("grading modified its inputs")
        status = outcome
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        emit("execution.error", message=str(exc))
    expected = expect_fail and status == "reject" and matched
    emit("session.finish", status=status, expected_failure=expected)
    payload = {
        "task_id": task.task_id,
        "definition": task.filename,
        "status": status,
        "passed": status == "pass",
        "python": platform.python_version(),
        "events": events,
        "expected_failure": expected,
        "checks": rows,
        "timeout": timeout,
    }
    (session / "log.json").write_text(
        json.dumps(payload, sort_keys=True, indent=2) + "\n"
    )
    if status != "error":
        (session / "manifest.json").write_text(
            json.dumps(snapshot(session), sort_keys=True, indent=2) + "\n"
        )
    latest = session.parent / "latest"
    if not latest.exists() or latest.is_symlink():
        link = session.parent / (".latest-" + uuid.uuid4().hex)
        link.symlink_to(session.name, target_is_directory=True)
        link.replace(latest)
    return LiteRunResult(session, status, expected, events, rows)


def regrade(session):
    """Verify the original bundle before running only the frozen checks in a new copy."""
    root = Path(session).resolve()
    expected = json.loads((root / "manifest.json").read_text())
    current = snapshot(root)
    current.pop("manifest.json")
    if current != expected:
        raise ValueError("snapshot changed since grading")
    original = json.loads((root / "log.json").read_text())
    with tempfile.TemporaryDirectory() as temp:
        copy = Path(temp) / "copy"
        shutil.copytree(root, copy)
        status, rows, _ = grade(
            load_task(copy / "task" / original["definition"]),
            copy / "workspace",
            lambda *args, **kwargs: None,
            original["timeout"],
        )
        if (
            status != original["status"]
            or json.dumps(rows, sort_keys=True)
            != json.dumps(original["checks"], sort_keys=True)
            or snapshot(copy) != snapshot(root)
        ):
            raise ValueError("fresh verdict or artifacts differ")
    return f"Reproduced {status} · {len(rows)} checks"


def replay(session):
    log = json.loads((Path(session) / "log.json").read_text())
    lines = [
        f"task={log['task_id']} passed={log['passed']} expected_failure={log['expected_failure']}"
    ]
    for event in log["events"]:
        fields = " ".join(
            f"{k}={v!r}"
            for k, v in event.items()
            if k not in {"ts", "type"} and v != ""
        )
        lines.append(f"{event['ts']} {event['type']} {fields}".rstrip())
    for row in log.get("checks", []):
        if row["difference"]:
            lines.append(f"{row['id']} {row['rule']} {row['difference']}")
    return "\n".join(lines) + "\n"
