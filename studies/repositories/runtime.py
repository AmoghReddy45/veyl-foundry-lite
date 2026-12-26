"""Materialize pinned Git snapshots and run probes on a disposable checkout."""

import io, json, os, shutil, sys, tempfile, subprocess, tarfile
from pathlib import Path
from contextlib import contextmanager
from patching import HERE, PINS, amend


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, check=True, timeout=300
    ).stdout


def prepare(work, name, download=False):
    job = PINS[name]
    repo = work / "repos" / name
    if not repo.exists() and download:
        repo.mkdir(parents=True)
        git(repo, "init", "-q")
        git(
            repo,
            "fetch",
            "--depth=2",
            "https://github.com/" + job["repo"] + ".git",
            job["target"],
        )
    if git(repo, "rev-parse", job["target"] + "^1").decode().strip() != job["parent"]:
        raise ValueError("wrong parent")
    for kind in ("parent", "target"):
        folder = work / "trees" / name / kind
        if folder.exists():
            continue
        folder.parent.mkdir(parents=True, exist_ok=True)
        content = git(repo, "archive", "--format=tar", job[kind])
        with tarfile.open(fileobj=io.BytesIO(content)) as archive:
            with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
                stage = Path(temp) / "snapshot"
                archive.extractall(
                    stage,
                    members=[m for m in archive if m.isfile() or m.isdir()],
                    filter="data",
                )
                stage.rename(folder)


def run(job, root, python, probe=None, tests=None, verbose=False):
    if sys.platform != "darwin":
        raise RuntimeError("Live execution requires macOS Seatbelt")
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp).resolve()
        (scratch / "pytest.ini").write_text("[pytest]\n")
        env = {
            "HOME": str(scratch),
            "TMPDIR": str(scratch),
            "TZ": "UTC",
            "PATH": os.defpath,
            "LANG": "en_US.UTF-8",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "HYPOTHESIS_STORAGE_DIRECTORY": str(scratch / "hypothesis"),
        }
        request = dict(
            root=str(root.resolve()),
            src=job["src"],
            package=job["package"],
            probe=probe,
            tests=tests,
            verbose=verbose,
        )
        proc = subprocess.run(
            [str(python), "-I", "-B", str(HERE / "worker.py")],
            capture_output=True,
            cwd=temp,
            input=json.dumps(request),
            text=True,
            env=env,
            timeout=45,
        )
        if proc.returncode:
            raise RuntimeError(f"worker {proc.returncode}: {proc.stderr[:350]}")
        return json.loads(proc.stdout)


@contextmanager
def checkout(work, name, changes, *, audit=False):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp).resolve() / "repo"
        trees = work / "trees" / name
        shutil.copytree(
            trees / "parent",
            path,
            ignore=shutil.ignore_patterns("tests", "__pycache__"),
        )
        for file, source in changes.items():
            (path / file).write_text(source)
        if audit:
            shutil.copytree(trees / "target" / "tests", path / "tests")
        yield path


def public(work, name, job, text):
    try:
        changes, diff = amend(work / "trees" / name / "parent", job, text)
    except ValueError as exc:
        return dict(status="invalid", detail=str(exc))
    with checkout(work, name, changes) as path:
        obs = run(job, path, work / "venv/bin/python", probe=job["public"])
    status = (
        "pass"
        if json.dumps(obs, sort_keys=True)
        == json.dumps({"result": job["expected"]}, sort_keys=True)
        else "error"
        if "error" in obs
        else "reject"
    )
    return dict(status=status, detail=obs, diff=diff, files=sorted(changes))


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--download", action="store_true")
    args = p.parse_args()
    for name in PINS:
        prepare(args.work.resolve(), name, args.download)
        print("ready", name)
