"""Reconstruct the public tool interactions and lock common pool choices before audit."""

from pathlib import Path
import argparse
import tempfile
from collect import audit_request, code, parse_review, request
from design import MODELS, check_freeze, fingerprint, load, plan, probabilities, save
from execute import execute, preflight
from workflows import JOBS


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def listed(folder, names):
    require(
        {path.name for path in folder.iterdir()} == {n + ".json" for n in names},
        f"unexpected inventory in {folder}",
    )


def validate_cells(cells, n):
    require(isinstance(cells, list) and len(cells) == n, "case count")
    for cell in cells:
        require(
            isinstance(cell, dict)
            and (
                (
                    set(cell) == {"value"}
                    and type(cell["value"]) is list
                    and len(cell["value"]) <= 32
                    and all(type(v) is int and abs(v) < 10**8 for v in cell["value"])
                )
                or (
                    set(cell) == {"error"}
                    and isinstance(cell["error"], str)
                    and cell["error"]
                )
            ),
            "invalid observation",
        )


def public_ok(turn, w):
    return all(
        c.get("value") == y
        for c, (_, y) in zip(turn["public"], w["visible"], strict=True)
    )


def check_generation(turn, seed):
    require(
        turn["seed"] == seed
        and 0 < turn["generated_tokens"] <= 900
        and turn["prompt_tokens"] > 0
        and turn["seconds"] >= 0,
        "generation metadata",
    )


def attempts(root, live=False):
    check_freeze()
    listed(root / "attempts", [key for *_, key in plan(JOBS)])
    listed(root / "environment", MODELS)
    for model in MODELS:
        meta = load(root / "environment" / (model + ".json"))
        require(
            meta["weights"] and all(len(h) == 64 for h in meta["weights"].values()),
            "weight digest",
        )
    records = {}
    for name, model, seed, key in plan(JOBS):
        w = JOBS[name]
        a = load(root / "attempts" / (key + ".json"))
        require(
            (a["job"], a["model"], a["seed"], a["id"]) == (name, model, seed, key),
            "attempt identity",
        )
        require(a["prompt_hash"] == fingerprint(request(w)), "prompt drift")
        turns = a["turns"]
        require(
            len(turns) == (1 if public_ok(turns[0], w) else 2),
            "unexpected number of repairs",
        )
        for j, t in enumerate(turns):
            check_generation(t, seed + 10000 * j)
            validate_cells(t["public"], 2)
            if live:
                observed = [execute(code(t["text"]), x) for x, _ in w["visible"]]
                require(
                    observed == t["public"],
                    f"public replay drift at {key}, turn {j + 1}",
                )
        require(a["source"] == code(turns[-1]["text"]), "submission drift")
        records[key] = a
    return records


def reviewers(root):
    listed(root / "review", JOBS)
    result = {}
    for i, (name, w) in enumerate(JOBS.items()):
        r = load(root / "review" / (name + ".json"))
        check_generation(r, 7250 + i)
        require(r["prompt_hash"] == fingerprint(audit_request(w)), "review prompt")
        require(r["answers"] == parse_review(r["text"]), "review extraction drift")
        result[name] = r["answers"]
    return result


def survivors(records):
    return {
        key: a
        for key, a in records.items()
        if public_ok(a["turns"][-1], JOBS[a["job"]])
    }


def assign(pool, ids):
    # Neither answers nor solver metadata enter the selection function.
    result = {}
    for name, w in JOBS.items():
        rows = [pool[key] for key, job in ids.items() if name == job]
        weights, scores = probabilities(w, rows)
        result[name] = {
            "pairs": scores,
            "weights": {
                k: [str(p) for p in v] if v else None for k, v in weights.items()
            },
        }
    return result


def run(root, dest):
    preflight()
    accepted = survivors(attempts(root, live=True))
    ids = {k: a["job"] for k, a in accepted.items()}
    pool = {
        k: [execute(a["source"], x) for x in JOBS[a["job"]]["pool"]]
        for k, a in accepted.items()
    }
    selection = {"outputs": pool, "choices": assign(pool, ids)}
    save(dest / "selection.json", selection)
    print("Locked choices before audit for", len(pool), "public passers", flush=True)
    audit = {
        k: [execute(a["source"], x) for x in JOBS[a["job"]]["audit"]]
        for k, a in accepted.items()
    }
    save(
        dest / "audit.json", dict(selection_hash=fingerprint(selection), outputs=audit)
    )
    print("Audit complete.", flush=True)


def inspect(root):
    records = attempts(root)
    accepted = survivors(records)
    selection = load(root / "selection.json")
    audit = load(root / "audit.json")
    require(audit["selection_hash"] == fingerprint(selection), "audit binding")
    for part in (selection, audit):
        require(set(part["outputs"]) == set(accepted), "survivor mismatch")
        for row in part["outputs"].values():
            validate_cells(row, 6)
    ids = {k: a["job"] for k, a in accepted.items()}
    require(
        selection["choices"] == assign(selection["outputs"], ids), "selection drift"
    )
    return records, selection["outputs"], audit["outputs"], reviewers(root)


def live_check(root):
    with tempfile.TemporaryDirectory() as t:
        run(root, Path(t))
        for f in ("selection.json", "audit.json"):
            require(load(root / f) == load(Path(t) / f), "live outputs changed: " + f)
    print(
        "Every public interaction, pool output, choice and audit observation reproduced."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument(
        "--record", action="store_true", help="first execution in a new collection"
    )
    args = p.parse_args()
    if args.record:
        run(args.path, args.path)
    else:
        live_check(args.path)
