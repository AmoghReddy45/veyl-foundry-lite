"""Exploratory extra attempts with the same ceiling and cumulative public feedback."""

from pathlib import Path
import argparse
from collect import Engine, MODEL, next_messages, schedule
from jobs import jobs
from patching import HERE, digest, read, store, messages
from runtime import public
from study import require, check_lock


def continue_trial(work, name, row, cap, engine=None, replay=None):
    job = jobs[name]
    history = messages(work / "trees" / name / "parent", job)
    for t in row["arms"]["extended"]:
        response = row["streams"][t["stream"]]["text"]
        if t["outcome"]["status"] == "pass":
            return []
        history = next_messages(history, dict(text=response, outcome=t["outcome"]))
    added = []
    for i in range(2):
        seed = row["seed"] + (i + 2) * 100000
        if engine is not None:
            stream = engine.generate(history, seed, cap)
        else:
            stream = replay[i]["stream"]
            require(digest(history) == stream["prompt"], "continuation prompt drift")
        out = public(work, name, job, stream["text"])
        added.append(dict(stream=stream, outcome=out))
        if out["status"] == "pass":
            break
        history = next_messages(history, dict(text=stream["text"], outcome=out))
    return added


def extend(row, extra, cap, work=None):
    require(extra["prior"] == digest(row), "wrong continuation parent")
    added = extra["added"]
    if work:
        require(
            digest(continue_trial(work, row["job"], row, cap, replay=added))
            == digest(added),
            "continuation replay drift",
        )
    turns = row["arms"]["extended"].copy()
    already = turns[-1]["outcome"]["status"] == "pass"
    if already:
        require(added == [], "extended a success")
    else:
        require(
            added
            and len(added) == (1 if added[0]["outcome"]["status"] == "pass" else 2),
            "continuation stopping",
        )
    streams = row["streams"].copy()
    for i, a in enumerate(added):
        s = a["stream"]
        require(
            s["seed"] == row["seed"] + (i + 2) * 100000
            and s["max_tokens"] == cap
            and 0 < s["generated"] <= cap
            and s["input"] > 0,
            "continuation budget",
        )
        outcome = a["outcome"]
        if outcome["status"] == "invalid":
            require(
                "diff" not in outcome and isinstance(outcome["detail"], str),
                "invalid edit",
            )
        else:
            detail = outcome["detail"]
            status = (
                "error"
                if "error" in detail
                else "pass"
                if digest(detail) == digest({"result": jobs[row["job"]]["expected"]})
                else "reject"
            )
            require(
                status == outcome["status"]
                and outcome["diff"]
                and set(outcome["files"]) <= set(jobs[row["job"]]["files"]),
                "continuation status",
            )
        turns.append(dict(stream=len(streams), tokens=s["generated"], outcome=outcome))
        streams.append(s)
    return dict(row, streams=streams, arms=dict(row["arms"], continued=turns))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("models", type=Path)
    args = p.parse_args()
    work = args.work.resolve()
    lock = check_lock()
    folder = work / "records"
    require(
        not (folder / "selection.json").exists()
        and not (folder / "audit.json").exists(),
        "outcomes already opened",
    )
    require(
        read(HERE / "continuation.json")["implementation"]
        == digest((HERE / "extend.py").read_bytes()),
        "changed extension",
    )
    engine = Engine(args.models / MODEL)
    require(digest(engine.env) == lock["model"], "runtime drift")
    for i, (name, job, seed) in enumerate(schedule(jobs, False), 1):
        base = f"{name}-{seed}.json"
        dest = folder / "continuation" / base
        original = read(folder / "evaluation" / base)
        if not dest.exists():
            added = continue_trial(work, name, original, lock["cap"], engine)
            store(dest, dict(prior=digest(original), added=added))
        print("Continued", i, base, flush=True)


if __name__ == "__main__":
    main()
