"""Release transparent, row-level denominators and the decision on every attempt."""

import argparse
import csv
import io
from design import ROOT, plan
from analyze import ALL, verify
from replay import inspect, public_ok
from workflows import JOBS


def table(records):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return f.getvalue()


def render(folder):
    results = verify(folder)
    full = results["primary"]
    attempts, pool, audit, third = inspect(folder)
    rows = []
    workflows = []
    for name, model, seed, key in plan(JOBS):
        a = attempts[key]
        w = JOBS[name]
        turns = a["turns"]
        first = public_ok(turns[0], w)
        final = public_ok(turns[-1], w)
        failed = sorted(
            set(c["error"].split(":")[0] for c in turns[-1]["public"] if "error" in c)
        )
        row = full["workflows"][name]["decisions"].get(key)
        rows.append(
            dict(
                workflow=name,
                id=key,
                model=model,
                seed=seed,
                turns=len(turns),
                token_caps=sum(t["generated_tokens"] == 900 for t in turns),
                first_pass=int(first),
                visible_status="pass"
                if final
                else "execution_error"
                if failed
                else "wrong_output",
                final_error="|".join(failed),
                audit_status=("fail" if row["audit_misses"] else "pass")
                if row
                else "untested",
                audit_misses="|".join("A" + str(i + 1) for i in row["audit_misses"])
                if row
                else "",
                question_misses="|".join("Q" + str(i + 1) for i in row["pool_misses"])
                if row
                else "",
                **{m: row["approvals"][m] if row else 0 for m in ALL},
            )
        )
    for name in JOBS:
        task = full["workflows"][name]
        v = task["visible"]

        def picks(rule):
            return "|".join(f"Q{i + 1}" for i in task["picks"][rule]) if v else ""

        workflows.append(
            dict(
                workflow=name,
                attempts=6,
                visible_pass=v,
                audit_pass=task["audit_pass"],
                distinct_code=task["distinct_sources"],
                distinct_outputs=task["distinct_behaviors"],
                boundary_pick=picks("boundary"),
                max_pick=picks("disagreement"),
                audit_agreement=len(
                    results["agreement"]["workflows"][name]["audit_indices"]
                ),
                **{m: task["methods"][m]["wrong"] if v else "" for m in ALL},
            )
        )
    return {"attempts.csv": table(rows), "workflows.csv": table(workflows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, content in render(ROOT / "records").items():
        path = ROOT / name
        if args.check:
            if path.read_text() != content:
                raise SystemExit("stale table " + name)
        else:
            path.write_text(content)
