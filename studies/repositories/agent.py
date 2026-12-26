"""Collect three fresh Codex CLI submissions per pinned public parent."""

import argparse
import difflib
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from collections import Counter
from pathlib import Path

from jobs import jobs
from patching import HERE, digest, read, store
from study import check_lock, require

LIMIT = 300
REPEATS = 3
FLAGS = [
    "exec",
    "--ignore-user-config",
    "--no-read-memories",
    "--no-subagents",
    "--disable",
    "apps",
    "--disable",
    "shell_snapshot",
    "--web-search",
    "disabled",
    "--ephemeral",
    "--skip-git-repo-check",
    "--sandbox",
    "workspace-write",
    "--effort",
    "medium",
    "--reasoning-summary",
    "none",
    "--color",
    "never",
    "--json",
]


def schedule():
    for i in range(1, REPEATS + 1):
        for name in jobs:
            yield f"{name}-{i}", name


def prompt(job):
    return f"""Implement the following behavior in the local checkout. Inspect the repository and edit the code directly. Your submission is the final filesystem diff.

{job["request"]}

Work independently. Use only this directory and local shell and editing tools. No web, network, git commands, external tools or agents, other checkouts, history, package installs or files outside this checkout. Only modify existing Python implementation files in the package. Do not edit tests, fixtures, docs, config, examples, stubs or the visible check. You may inspect the existing tests and run focused checks. No commits. You have five minutes. Finish promptly after testing. Keep the final answer to a short summary.

Run python3 visible_check.py for the supplied example. Python dependencies are installed. For other checks, put {job["src"]} first on PYTHONPATH and use python3 -m pytest if needed. Here is the example.

{job["public"]}

Expected JSON output
{json.dumps(job["expected"], ensure_ascii=False)}
"""


def visible(job):
    return f"""import sys, json
sys.path.insert(0, {job["src"]!r})
{job["public"]}
print(json.dumps(result,ensure_ascii=False))
assert json.loads(json.dumps(result)) == {job["expected"]!r}
"""


def allowed(job, file):
    path = Path(file)
    roots = [job["package"]]
    if job["package"] == "attr":
        roots.append("attrs")
    return (
        not path.is_absolute()
        and ".." not in path.parts
        and path.suffix == ".py"
        and any(path.is_relative_to(Path(job["src"]) / r) for r in roots)
        and "tests" not in path.parts
    )


def inventory(path):
    return {
        f.relative_to(path).as_posix(): (
            None if f.is_symlink() else hashlib.sha256(f.read_bytes()).hexdigest()
        )
        for f in path.rglob("*")
        if (f.is_symlink() or f.is_file())
        and not {"__pycache__", ".pytest_cache", ".hypothesis"}.intersection(
            f.relative_to(path).parts
        )
    }


def capture(before, tree, base, job):
    after = inventory(tree)
    ops = {}
    diffs = []
    blocked = 0
    for f in sorted(set(before) | set(after)):
        if before.get(f) == after.get(f) and f in after and f in before:
            continue
        if not (allowed(job, f) and before.get(f) and after.get(f)):
            blocked += 1
            continue
        orig = (base / f).read_text().splitlines(True)
        try:
            now = (tree / f).read_text().splitlines(True)
        except UnicodeDecodeError:
            blocked += 1
            continue
        if orig == now:
            continue
        ops[f] = [
            [i, j, now[u:v]]
            for kind, i, j, u, v in difflib.SequenceMatcher(
                None, orig, now, autojunk=False
            ).get_opcodes()
            if kind != "equal"
        ]
        diffs.extend(difflib.unified_diff(orig, now, "a/" + f, "b/" + f))
    return {"changes": ops, "diff": "".join(diffs), "disallowed_changes": blocked}


def decode_events(path):
    count = Counter()
    usage = {}
    for line in path.read_text(errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "turn.completed":
            usage = {
                k: n
                for k, n in event.get("usage", {}).items()
                if k.endswith("_tokens") and isinstance(n, int)
            }
        if event.get("type") == "item.completed":
            item = event["item"]
            if item.get("type") in (
                "command_execution",
                "file_change",
                "mcp_tool_call",
                "web_search",
                "collab_tool_call",
            ):
                count[item["type"]] += 1
    return dict(count), usage


def run_agent(work, key, name, envdir, cli):
    job = jobs[name]
    base = work / "trees" / name / "parent"
    with tempfile.TemporaryDirectory(prefix="trial-") as d:
        scratch = Path(d).resolve()
        tree = scratch / "repo"
        shutil.copytree(base, tree)
        (tree / "visible_check.py").write_text(visible(job))
        before = inventory(tree)
        folders = [
            envdir / "bin",
            cli.parent,
            Path("/usr/bin"),
            Path("/bin"),
            Path("/usr/sbin"),
            Path("/sbin"),
        ]
        if shutil.which("rg"):
            folders.append(Path(shutil.which("rg")).parent)
        env = {
            "HOME": str(Path.home()),
            "PATH": os.pathsep.join(map(str, folders)),
            "TMPDIR": str(scratch),
            "LANG": "en_US.UTF-8",
            "SHELL": "/bin/zsh",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        }
        if "CODEX_HOME" in os.environ:
            env["CODEX_HOME"] = os.environ["CODEX_HOME"]
        command = [str(cli), *FLAGS, "-C", str(tree), "-"]
        path = scratch / "events.jsonl"
        start = time.monotonic()
        timed_out = False
        with path.open("w") as out, (scratch / "err").open("w") as err:
            proc = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=out,
                stderr=err,
                text=True,
                cwd=tree,
                env=env,
                start_new_session=True,
            )
            try:
                proc.communicate(prompt(job), timeout=LIMIT)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        elapsed = round(time.monotonic() - start, 3)
        counts, usage = decode_events(path)
        if (proc.returncode or not usage) and not counts and not timed_out:
            # Stop on a transport or authentication error before any observed action.
            private = work / "agent-errors"
            private.mkdir(mode=0o700, exist_ok=True)
            for f in (path, scratch / "err"):
                shutil.copyfile(f, private / (key + "-" + f.name))
            raise RuntimeError(
                "CLI infrastructure error before a tool call, inspect private log"
            )
        data = capture(before, tree, base, job)
        return {
            "job": name,
            "id": key,
            "prompt": digest(prompt(job)),
            "status": "timeout"
            if timed_out
            else "complete"
            if usage and proc.returncode == 0
            else "interrupted",
            "seconds": elapsed,
            "tools": counts,
            "usage": usage,
            **data,
        }


def plan():
    return {
        "primary": digest(check_lock()),
        "order": [k for k, n in schedule()],
        "files": {f: digest((HERE / f).read_bytes()) for f in ["agent.py", "AGENT.md"]},
        "prompts": {n: digest(prompt(j)) for n, j in jobs.items()},
        "cli": "codex-cli 0.180.0-alpha.5.1",
        "flags": FLAGS,
        "timeout": LIMIT,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--freeze", action="store_true")
    args = p.parse_args()
    work = args.work.resolve()
    lock = HERE / "agent.json"
    if args.freeze:
        store(lock, plan())
    else:
        require(read(lock) == plan(), "agent design drift")
        cli = Path(shutil.which("codex"))
        require(
            subprocess.check_output([cli, "--version"], text=True).strip()
            == plan()["cli"],
            "CLI drift",
        )
        with tempfile.TemporaryDirectory(prefix="python-") as d:
            envdir = Path(d).resolve() / "venv"
            shutil.copytree(work / "venv", envdir, symlinks=True)
            for key, name in schedule():
                dest = work / "agents" / "attempts" / (key + ".json")
                if dest.exists():
                    continue
                result = run_agent(work, key, name, envdir, cli)
                store(dest, result)
                print(
                    key,
                    result["status"],
                    result["seconds"],
                    len(result["changes"]),
                    "files",
                    result["disallowed_changes"],
                    "out of scope",
                    result["tools"],
                    flush=True,
                )
