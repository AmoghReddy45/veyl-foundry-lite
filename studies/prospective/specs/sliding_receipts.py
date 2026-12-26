"""Reversible deduplication over delivery receipts"""

repo = "more_itertools"
request = """Implement receipt_window(iterable, *, horizon, key, retract) exported by more_itertools and more_itertools.more. Lazily yield (original zero-based index, item) on first delivery for a key or when more than horizon input positions have passed since its most recent normal delivery. Suppressed duplicates refresh the clock. Retraction events forget only their key, consume an index and never yield. None clears all keys without calling either callback and consumes an index. Call key and retract once per non-None event. Support unhashable list keys by equality. No lookahead, handle one-shot input, reject negative horizon with ValueError."""
axes = [
    [
        ["a", "a", "b"],
        ["a", "a", "a", "a"],
        ["a", "b", "-a", "a", "b"],
        ["a", None, "a", "-b", "a"],
        [],
        ["a", "b", "b", "a", "b"],
    ],
    [1, 2, 0, -1, 4],
    [False, True],
    [False, True],
]
mutation = ["last.append((k,i))", "last.append((k,i if prev is None else prev))"]
anchor = [[[0, "a"], [2, "b"]], [1, 3], 3, 3]


def exercise(case):
    import more_itertools as m
    from more_itertools.more import receipt_window

    events, horizon, lists, upper = case
    seen, ks, rs = [], [], []

    def source():
        for ev in events:
            seen.append(ev)
            yield ev

    def key(v):
        ks.append(v)
        k = v.lstrip("-")
        if upper:
            k = k.upper()
        return [k] if lists else k

    try:
        out, reads = [], []
        for i, e in m.receipt_window(
            source(),
            horizon=horizon,
            key=key,
            retract=lambda v: rs.append(v) or v.startswith("-"),
        ):
            out.append([i, e])
            reads.append(len(seen))
        return [out, reads, len(ks), len(rs)]
    except ValueError:
        return "invalid"


def install():
    import more_itertools as m

    def receipt(iterable, *, horizon, key, retract):
        if horizon < 0:
            raise ValueError
        last = []
        for i, x in enumerate(iterable):
            if x is None:
                last = []
                continue
            k = key(x)
            prev = next((j for p, j in last if k == p), None)
            last = [(p, j) for p, j in last if p != k and i - j <= horizon]
            if not retract(x):
                last.append((k, i))
                if prev is None or i - prev > horizon:
                    yield i, x

    m.receipt_window = m.more.receipt_window = receipt
