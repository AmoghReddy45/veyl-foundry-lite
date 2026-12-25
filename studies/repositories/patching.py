"""Exact line-range replacement against a pinned, immutable source."""

from pathlib import Path
import difflib, hashlib, json, re

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text())


def store(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        f.write(
            json.dumps(
                data, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
            )
            + "\n"
        )


def digest(data):
    if not isinstance(data, bytes):
        data = json.dumps(
            data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    return hashlib.sha256(data).hexdigest()


PINS = read(HERE / "pins.json")
SYSTEM = """You are repairing a real Python package. Work from the original numbered excerpts below. Output ONLY a series of line replacements, followed by @@ END on its own line. Each header is @@ FILE_LETTER FIRST LAST where FIRST and LAST are inclusive original line numbers. Next lines are the replacement Python, with literal indentation and NO line numbers. For insertion, replace a single existing line with itself and the new lines. For deletion provide no content. Multiple nonoverlapping ranges allowed. Unmentioned lines are preserved. Use only necessary edits, no explanations, comments, docstrings or markdown fences. Example:
@@ A 17 17
    return value + 1
@@ B 42 42
import sys
import os
@@ END"""


def context(root, job):
    parts = []
    for idx, (file, windows) in enumerate(
        zip(job["files"], job["windows"], strict=True)
    ):
        lines = (root / file).read_text().splitlines()
        parts.append(f"FILE {chr(65 + idx)} {file}")
        for a, b in windows:
            parts.append(
                "\n".join(
                    f"{n}|{lines[n - 1]}" for n in range(a, min(len(lines), b) + 1)
                )
            )
    return "\n...\n".join(parts)


def messages(root, job):
    task = (
        job["request"]
        + "\nPublic check:\n"
        + job["public"]
        + "\nExpected result: "
        + json.dumps(job["expected"], ensure_ascii=False)
    )
    return [
        dict(role="system", content=SYSTEM),
        dict(role="user", content=task + "\n" + context(root, job)),
    ]


def amend(root, job, text):
    source = {f: (root / f).read_text().splitlines(keepends=True) for f in job["files"]}
    edits = []
    for line in text.splitlines():
        if line.strip() == "@@ END":
            break
        if line.startswith("```"):
            continue
        if line.startswith("@@"):
            match = re.fullmatch(r"@@\s+([A-Z])\s+(\d+)\s+(\d+)\s*", line)
            if not match:
                raise ValueError("invalid header, expected @@ A 10 12")
            idx = ord(match[1]) - 65
            a, b = map(int, [match[2], match[3]])
            if idx >= len(source) or not any(
                l <= a <= b <= h for l, h in job["windows"][idx]
            ):
                raise ValueError("outside the supplied ranges: " + line[:100])
            file = job["files"][idx]
            if b > len(source[file]):
                raise ValueError("line past end of " + file)
            edits.append((file, a, b, []))
        elif edits:
            edits[-1][-1].append(line.rstrip() + "\n")
        elif line.strip():
            raise ValueError(
                "start with @@ A 10 12 using the relevant file and line range"
            )
    else:
        raise ValueError("incomplete patch, missing @@ END")
    if not edits:
        raise ValueError("no changes submitted")
    changed = {}
    diff = []
    for file, original in source.items():
        lines = original.copy()
        prev = len(lines) + 1
        for f, a, b, body in sorted(edits, reverse=True):
            if f != file:
                continue
            if b >= prev:
                raise ValueError("overlapping edits in " + file)
            lines[a - 1 : b] = body
            prev = a
        if lines != original:
            code = "".join(lines)
            try:
                compile(code, file, "exec")
            except SyntaxError as err:
                raise ValueError(
                    f"{file} line {err.lineno}: {err.msg} ({(err.text or '').strip()[:100]})"
                ) from None
            changed[file] = code
            diff.extend(difflib.unified_diff(original, lines, "a/" + file, "b/" + file))
    if not changed:
        raise ValueError("no change to source")
    return changed, "".join(diff)
