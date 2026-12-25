"""Fresh Python process per case. macOS Seatbelt required. No unsandboxed fallback."""

import json, subprocess, sys, tempfile
from pathlib import Path

WORKER = r"""
import contextlib,io,json,resource,sys,ctypes
sandbox=ctypes.CDLL("/usr/lib/libsandbox.dylib")
message=ctypes.c_char_p()
if sandbox.sandbox_init(sys.argv[1].encode(),0,ctypes.byref(message))!=0:
    raise RuntimeError("sandbox setup failed")
sys.argv=["submission.py"]
resource.setrlimit(resource.RLIMIT_CPU,(1,2))
resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
resource.setrlimit(resource.RLIMIT_NOFILE,(20,20))
source,x=json.load(sys.stdin)
try:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ns={}
        exec(compile(source,"submission.py","exec"),ns)
        y=ns["solve"](x)
        if not (type(y) is list and len(y)<=32 and all(type(v) is int and abs(v)<10**8 for v in y)):
            raise ValueError("expected a short list of integers")
    print(json.dumps({"value":y}))
except BaseException as err:
    print(json.dumps({"error":type(err).__name__+": "+str(err)[:160]}))
"""


def execute(code, rows):
    if sys.platform != "darwin":
        raise RuntimeError(
            "Live replay requires macOS Seatbelt. Record analysis is portable."
        )
    policy = f"""(version 1)
    (deny default)
    (allow file-read* (subpath {json.dumps(sys.base_prefix)}) (subpath "/System/Library")
        (subpath "/usr/lib") (literal "/dev/null") (literal "/dev/random")
        (literal "/dev/urandom") (literal "/dev/fd") (literal "/usr/share/zoneinfo/UTC"))
    (allow sysctl-read)
    """
    with tempfile.TemporaryDirectory() as d:
        cmd = [
            str(Path(sys.executable).resolve()),
            "-I",
            "-S",
            "-B",
            "-c",
            WORKER,
            policy,
        ]
        try:
            p = subprocess.run(
                cmd,
                cwd=d,
                env={"PATH": "/usr/bin:/bin", "TZ": "UTC", "HOME": d},
                input=json.dumps([code, rows]),
                text=True,
                capture_output=True,
                timeout=4,
            )
        except subprocess.TimeoutExpired:
            return {"error": "timeout"}
        if p.returncode in (-9, -24):
            return {"error": "resource limit"}
        if p.returncode:
            raise RuntimeError(f"worker failed: {p.returncode} {p.stderr[:350]}")
        answer = json.loads(p.stdout)
        if set(answer) not in ({"value"}, {"error"}):
            raise ValueError("invalid worker response")
        return answer


def preflight():
    if execute("def solve(x): return [len(x)]", [[1]]) != {"value": [1]}:
        raise RuntimeError("worker startup")
    probe = (
        "def solve(x):\n    open("
        + repr(str(Path(__file__).resolve()))
        + ")\n    return []"
    )
    if "PermissionError" not in execute(probe, []).get("error", ""):
        raise RuntimeError("file isolation unavailable")
