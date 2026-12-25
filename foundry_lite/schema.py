from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class PublicTask:
    root: Path
    task_id: str
    prompt: str
    workspace: str
    public_checks: tuple[str, ...]
    public_solution: str | None
    metadata: dict[str, Any]
    solution_target: str | None = None
    check_format: str = "exit"
    expected_failure: str | None = None
    check_count: int | None = None
    expected_difference: dict | None = None
    filename: str = "task.yaml"

    @property
    def workspace_dir(self) -> Path:
        return self.root / self.workspace


def _text(value, key):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected nonempty string for {key}")
    return value


def _inside(root, name):
    path = Path(_text(name, "path"))
    if (
        path.is_absolute()
        or ".." in path.parts
        or path == Path(".")
        or not (root / path).resolve().is_relative_to(root)
    ):
        raise ValueError(f"Path must stay below {root}: {path}")
    return str(path)


def load_task(path: str | Path) -> PublicTask:
    root = Path(path).resolve()
    task_file = root / "task.yaml" if root.is_dir() else root
    data = yaml.safe_load(task_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != "public-0.1":
        raise ValueError(f"{task_file} must use schema_version public-0.1")
    checks = data.get("public_checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("public_checks must be a nonempty list")
    root = task_file.parent
    workspace = _inside(root, data.get("workspace", "workspace"))
    if not (root / workspace).is_dir():
        raise ValueError("Missing workspace")
    solution = data.get("public_solution")
    target = None
    if solution is not None:
        solution = _inside(root, solution)
        target = _inside(
            root / workspace, data.get("solution_target", Path(solution).name)
        )
    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be a mapping")
    fmt = data.get("check_format", "exit")
    count = data.get("check_count")
    expected = data.get("expected_failure")
    if fmt not in ("exit", "foundry-v1"):
        raise ValueError("Unrecognized check_format")
    if fmt == "foundry-v1" and (type(count) is not int or count < 1):
        raise ValueError("Structured tasks require a positive check_count")
    if expected is not None:
        _text(expected, "expected_failure")
        if fmt != "foundry-v1":
            raise ValueError("Expected failures require named assertions")
    diff = data.get("expected_difference")
    if diff is not None and (
        expected is None
        or not isinstance(diff, dict)
        or set(diff) != {"path", "expected", "observed"}
    ):
        raise ValueError(
            "expected_difference requires assertion ID, path, expected and observed"
        )
    return PublicTask(
        root,
        _text(data.get("id"), "id"),
        _text(data.get("task_prompt"), "task_prompt"),
        workspace,
        tuple(_text(c, "check") for c in checks),
        solution,
        metadata,
        target,
        fmt,
        expected,
        count,
        diff,
        task_file.name,
    )
