"""Executable policy checks. This module receives only workflow inputs."""

import itertools


def seating(rows):
    pending = []
    room = {}
    for group, n in rows:
        if n == 0:
            room.pop(group, None)
            pending = [p for p in pending if p[0] != group]
        elif group not in room and group not in dict(pending):
            pending.append((group, n))
        for g, size in pending.copy():
            if size + sum(room.values()) <= 5:
                room[g] = size
                pending.remove((g, size))
    return [sum(room.values()), sum(room), pending[0][0] if pending else 0]


def dispatch(rows):
    edges = {(a, b): cost for a, b, cost in rows}
    possible = []
    for n in range(5):
        for via in itertools.permutations(range(2, 6), n):
            path = [1, *via, 6]
            fees = [edges.get(edge, -1) for edge in itertools.pairwise(path)]
            if min(fees) >= 0:
                possible.append((sum(fees), n, path))
    return min(possible)[2] if possible else []


def edits(rows):
    history = [0]
    cursor = 0
    for op, n in rows:
        if op == 1 and history[cursor] != n:
            history = history[: cursor + 1] + [n]
            cursor += 1
        if op == 2:
            cursor = max(0, cursor - n)
        if op == 3:
            cursor = min(len(history) - 1, cursor + n)
        if op == 4:
            history = history[cursor:]
            cursor = 0
    return [history[cursor], cursor, len(history) - 1 - cursor]


def stock(rows):
    units = []
    filled = refused = 0
    for day, n, expiry in rows:
        units = sorted(d for d in units + [expiry] * n if d > day)
        if n < 0:
            if len(units) >= -n:
                filled -= n
                units = units[-n:]
            else:
                refused += 1
    return [len(units), filled, refused]


def queue(rows):
    tickets = {}
    total = 0
    for tick in range(21):
        for action in [3, 1, 2, 4]:
            for t, key, op in rows:
                if (tick, action) != (t, op):
                    continue
                if op == 3:
                    tickets.pop(key, None)
                if op == 1:
                    tickets.setdefault(key, 1)
                if op in (2, 4) and key in tickets:
                    tickets[key] = int(op == 4)
        if tick < 20:
            total += sum(tickets.values())
    return [total, sum(tickets.values()), len(tickets) - sum(tickets.values())]


def contest(rows):
    scores = {(person, round_id): score for person, round_id, score in rows}

    def ranking(player):
        kept = sorted(n for (p, _), n in scores.items() if p == player and n >= 0)
        if len(kept) >= 2:
            kept = kept[int(len(kept) > 2) :]
            return (-sum(kept), -kept[0], player)

    return [
        key[-1] for key in sorted(filter(None, map(ranking, {p for p, _ in scores})))
    ]


def monitor(rows):
    values = dict(rows)
    on = up = down = 0
    for stamp in sorted(values):
        pair = values.get(stamp - 1, 5), values[stamp]
        if not on and min(pair) >= 8:
            up += 1
            on = 1
        if on and max(pair) <= 3:
            down += 1
            on = 0
    return [up, down, on]


def handoff(rows):
    ledger = {}
    for p, a, b in rows:
        transfers = ledger.setdefault(p, [])
        owner = transfers[-1][1] if transfers else 0
        if owner == a and a != b and (a, b) not in transfers:
            transfers.append((a, b))
    n = sum(map(len, ledger.values()))
    return [n, len(rows) - n, sum(t[-1][1] for t in ledger.values() if t)]


def check():
    import json
    from pathlib import Path
    from workflows import JOBS

    gold = json.loads(Path(__file__).with_name("traces.json").read_text())
    if set(gold) != set(JOBS) or len(JOBS) != 8:
        raise ValueError("task inventory")
    errors = []
    for name, w in JOBS.items():
        public, expected = zip(*w["visible"])
        cases = [*public, *w["pool"], *w["audit"]]
        if [
            len(public),
            len(w["pool"]),
            len(w["audit"]),
            len(set(map(str, cases))),
        ] != [2, 6, 6, 14]:
            raise ValueError(name)
        for i, (x, y) in enumerate(
            zip(cases, [*expected, *gold[name][0], *gold[name][1]], strict=True)
        ):
            result = globals()[name](x)
            if result != y:
                errors.append((name, i, x, y, result))
    if errors:
        raise ValueError(errors)
    return gold


if __name__ == "__main__":
    check()
    print("112 manual expectations agree with executable policies.")
