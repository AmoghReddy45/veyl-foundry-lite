"""Start the restricted interpreter before loading any submitted code."""

import ctypes, contextlib, io, os, sys, json, resource, traceback
from pathlib import Path


def main():
    data = json.load(sys.stdin)
    root = Path(data["root"])
    scratch = Path.cwd()
    libs = Path(sys.prefix) / "lib" / "python3.12" / "site-packages"
    safe = json.dumps
    ancestors = " ".join("(literal " + safe(str(a)) + ")" for a in root.parents)
    policy = f"""(version 1)
    (deny default)
    (allow file-read* (subpath {safe(str(root))}) (subpath {safe(str(libs))})
        (subpath {safe(sys.base_prefix)}) (subpath "/System/Library") (subpath "/usr/lib")
        (literal "/dev/null") (literal "/dev/urandom") (literal "/dev/random")
        (literal "/usr/share/zoneinfo/UTC") (literal "/dev/fd"))
    (allow file-read* file-write* (subpath {safe(str(scratch))}))
    (allow file-write-data (literal "/dev/null")) (allow file-read-metadata {ancestors}) (allow sysctl-read)"""
    sandbox = ctypes.CDLL("/usr/lib/libsandbox.dylib")
    err = ctypes.c_char_p()
    if sandbox.sandbox_init(policy.encode(), 0, ctypes.byref(err)) != 0:
        raise RuntimeError("sandbox unavailable")
    resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (3_000_000,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (120, 120))
    sys.path[:0] = [str(root / data["src"]), str(root)]
    sys.argv = ["probe"]
    try:
        Path(__file__).read_text()
    except PermissionError:
        pass
    else:
        raise RuntimeError("worker can read the grader")
    tests = data.get("tests")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            pkg = __import__(data["package"])
            if not Path(pkg.__file__).resolve().is_relative_to(root):
                raise RuntimeError("wrong import path")
            if tests:
                os.chdir(root)
                import pytest

                class Observer:
                    def __init__(self):
                        self.verdicts = {}
                        self.errors = []

                    def pytest_collectreport(self, report):
                        if report.failed:
                            self.errors.append(report.nodeid)

                    def pytest_runtest_logreport(self, report):
                        if report.failed or report.skipped or report.when == "call":
                            self.verdicts[report.nodeid] = report.outcome

                tracker = Observer()
                args = [
                    "-c",
                    str(scratch / "pytest.ini"),
                    "--rootdir",
                    str(root),
                    "--confcutdir",
                    str(root),
                    "-q",
                    "--tb=short",
                    "-p",
                    "no:cacheprovider",
                    "--disable-warnings",
                    *[str(root / t) for t in tests],
                ]
                rc = int(pytest.main(args, plugins=[tracker]))
                out = dict(
                    rc=rc, tests=tracker.verdicts, collection_errors=tracker.errors
                )
                if data.get("verbose"):
                    out["log"] = buf.getvalue()[-3200:]
            else:
                scope = {}
                exec(compile(data["probe"], "probe", "exec"), scope)
                out = {"result": scope["result"]}
        except BaseException as exc:
            tb = traceback.extract_tb(exc.__traceback__)
            out = {
                "error": type(exc).__name__ + ": " + str(exc)[:200],
                "at": f"{Path(tb[-1].filename).name}:{tb[-1].lineno}",
            }
    raw = json.dumps(out, allow_nan=False)
    print(
        raw.replace(str(scratch), "<scratch>")
        .replace(str(root), "<tree>")
        .replace(str(libs), "<libs>")
        .replace(sys.base_prefix, "<python>")
    )


if __name__ == "__main__":
    main()
