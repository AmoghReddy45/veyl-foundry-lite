"""Supplementary deterministic cross-check written after seeing results.

The eight alternative calculations below receive only raw inputs. Same author,
so these are debugging witnesses, never additional independent expert votes.
"""

import argparse
import heapq
import json
from pathlib import Path
from workflows import JOBS


def seating(rows):
    # Re-evaluate queue priority after each individual admission.
    live = {}  # insertion order is the original request order
    inside = set()
    for group, n in rows:
        if n:
            live.setdefault(group, n)
        else:
            live.pop(group, None)
            inside.discard(group)
        while True:
            free = 5 - sum(live[g] for g in inside)
            fits = next((g for g in live if g not in inside and live[g] <= free), None)
            if fits is None:
                break
            inside.add(fits)
    waiting = [g for g in live if g not in inside]
    return (
        [5 - free, sum(inside), next(iter(waiting), 0)],
        f"Seated group IDs {sorted(inside)}. Waiting in order {waiting}. Free seats {free}.",
    )


def dispatch(rows):
    graph = {n: {} for n in range(1, 7)}
    for a, b, fee in rows:
        if fee < 0:
            graph[a].pop(b, None)
        else:
            graph[a][b] = fee
    heap = [(0, 0, [1])]
    while heap:
        cost, legs, path = heapq.heappop(heap)
        if path[-1] == 6:
            return (
                path,
                f"Minimum fee {cost} over {legs} edges. Ordered by fee, length and complete path.",
            )
        for node, c in graph[path[-1]].items():
            if node not in path:
                heapq.heappush(heap, (cost + c, legs + 1, path + [node]))
    return [], "No reachable route to 6 in the final graph."


def edits(rows):
    now = 0
    undo, redo = [], []
    for op, n in rows:
        if op == 1 and n != now:
            undo.append(now)
            now = n
            redo.clear()
        elif op in (2, 3):
            take, put = (undo, redo) if op == 2 else (redo, undo)
            for _ in range(min(n, len(take))):
                put.append(now)
                now = take.pop()
        elif op == 4:
            undo.clear()
    return [
        now,
        len(undo),
        len(redo),
    ], f"Undo stack {undo}. Redo stack {redo}. Top at right."


def stock(rows):
    lots = {}
    orders = []
    for day, n, end in rows:
        lots = {t: q for t, q in lots.items() if t > day}
        if n > 0 and end > day:
            lots[end] = lots.get(end, 0) + n
        if n >= 0:
            continue
        remaining = -n
        if sum(lots.values()) < remaining:
            orders.append(0)
            continue
        orders.append(remaining)
        for expiry in sorted(lots):
            consumed = min(lots[expiry], remaining)
            lots[expiry] -= consumed
            remaining -= consumed
    return (
        [sum(lots.values()), sum(orders), orders.count(0)],
        f"Fulfillments in request order {orders}. Zero marks rejection. Remaining lots by expiry {lots}.",
    )


def queue(rows):
    duration = active = paused = 0
    intervals = []
    for key in sorted({r[1] for r in rows}):
        status = "absent"
        for t, _, op in sorted(
            (r for r in rows if r[1] == key),
            key=lambda r: (r[0], [3, 1, 2, 4].index(r[2])),
        ):
            if op in [2, 3] and status == "running":
                intervals.append((key, start, t))
                duration += t - start
                status = "paused"
            if op == 3:
                status = "absent"
            if (op == 1 and status == "absent") or (op == 4 and status == "paused"):
                start = t
                status = "running"
        if status == "running":
            duration += 20 - start
            active += 1
            intervals.append((key, start, 20))
        paused += int(status == "paused")
    return [
        duration,
        active,
        paused,
    ], f"Active intervals (ticket, start, excluded end) {intervals}."


def contest(rows):
    people = {}
    for player, round_id, n in rows:
        person = people.setdefault(player, {})
        if n < 0:
            person.pop(round_id, None)
        else:
            person[round_id] = n
    totals = {}
    for p, events in people.items():
        scores = list(events.values())
        if len(scores) < 2:
            continue
        if len(scores) > 2:
            scores.remove(min(scores))
        totals[p] = (sum(scores), min(scores))
    order = sorted(sorted(totals), key=totals.get, reverse=True)
    return (
        order,
        f"Eligible players with (retained sum, minimum) {totals}. Lower ID wins an exact tie.",
    )


def monitor(rows):
    previous = None
    high = low = 0
    starts = []
    stops = []
    samples = {}
    for t, v in rows:
        samples[t] = v
    for t, v in sorted(samples.items()):
        if previous != t - 1:
            high = low = 0
        high = high + 1 if v >= 8 else 0
        low = low + 1 if v <= 3 else 0
        previous = t
        if high == 2 and len(starts) == len(stops):
            starts.append(t)
        if low == 2 and len(starts) > len(stops):
            stops.append(t)
    return [
        len(starts),
        len(stops),
        len(starts) - len(stops),
    ], f"Raised at {starts}. Cleared at {stops}."


def handoff(rows):
    owner = {}
    done = set()
    accepted = []
    for index, (p, a, b) in enumerate(rows, 1):
        if a == b or (p, a, b) in done or a != owner.get(p, 0):
            continue
        accepted.append(index)
        done.add((p, a, b))
        owner[p] = b
    return [
        len(accepted),
        len(rows) - len(accepted),
        sum(owner.values()),
    ], f"Accepted rows {accepted}. Final owners {owner}."


def writeup():
    methods = {
        f.__name__: f
        for f in (seating, dispatch, edits, stock, queue, contest, monitor, handoff)
    }
    derived = {
        job: [methods[job](case) for case in w["audit"]] for job, w in JOBS.items()
    }
    here = Path(__file__).resolve().parent
    key = json.loads((here / "traces.json").read_text())
    report = [
        "# All 48 audit decisions",
        "",
        "This supplementary check came after the run. [Alternative algorithms](audit_check.py) take only the inputs and compute a short witness. They share an author with the frozen rules and did not change the study. The blind model’s answer appears even when it disagrees. A model disagreement alone does not decide which answer is correct.",
        "",
    ]
    matches = 0
    for name, w in JOBS.items():
        third = json.loads(
            (here / "records" / "review" / (name + ".json")).read_text()
        )["answers"]
        report.extend(["## " + name.title(), "", w["policy"], ""])
        for i, (answer, reason) in enumerate(derived[name]):
            if answer != key[name][1][i]:
                raise ValueError(f"new disagreement in {name} A{i + 1}")
            match = answer == third[i]
            matches += match
            report.extend(
                [
                    f"**A{i + 1}** · Input `{w['audit'][i]}`",
                    "",
                    f"Frozen rule and supplementary check `{answer}` · Blind model `{third[i]}` · {'Agree' if match else '**Disagree**'}",
                    "",
                    reason,
                    "",
                ]
            )
    print(f"Alternative checks agree on 48/48. Blind reviewer matches on {matches}/48.")
    return "\n".join(report).rstrip() + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    file = Path(__file__).with_name("AUDIT.md")
    output = writeup()
    if args.check:
        if file.read_text() != output:
            raise SystemExit("case explanations changed")
    else:
        file.write_text(output)
