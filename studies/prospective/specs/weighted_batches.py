"""Ordered microbatches with lane barriers and bounded lookahead"""

repo = "more_itertools"
request = """Expose dispatch_batches(iterable, *, weight, lane, capacity, max_count=3) from more_itertools and more_itertools.more. Lazily emit lists of consecutive same-lane items. Stop a batch before crossing capacity or after max_count items. An item equal to capacity closes immediately, as does reaching capacity by sum. Oversized items form singletons. A None item flushes, never reaches callbacks and is dropped. Consume nothing at construction. Call each callback once per non-None item, never pull ahead after closing by count or weight, otherwise at most one lookahead. Reject nonpositive limits and negative weights with ValueError. No empty batches."""
axes = [
    [[1, 2, 3], [1, None, 2, 0, 3], [5, 1, 1, 2, 8], [0, 0, 1, 0], [], [1, -1, 2]],
    [3, 5, 1, 0],
    [3, 1, 2],
    [False, True],
]
mutation = ["len(group)>=max_count", "len(group)>max_count"]
anchor = [[[1, 2], [3]], [2, 3], [1, 2, 3], [1, 2, 3]]


def exercise(case):
    import more_itertools as m
    from more_itertools.more import dispatch_batches

    items, capacity, count, lanes = case
    seen, w, k = [], [], []

    def source():
        for i in items:
            seen.append(i)
            yield i

    try:
        rows = dispatch_batches(
            source(),
            weight=lambda v: w.append(v) or v,
            lane=lambda v: k.append(v) or (v % 2 if lanes else 0),
            capacity=capacity,
            max_count=count,
        )
        if seen or m.dispatch_batches is not dispatch_batches:
            return "eager"
        outputs, reads = [], []
        for batch in rows:
            outputs.append(list(batch))
            reads.append(len(seen))
        return [outputs, reads, w, k]
    except ValueError:
        return "invalid"


def install():
    import more_itertools as m

    def batches(iterable, *, weight, lane, capacity, max_count=3):
        if capacity <= 0 or max_count <= 0:
            raise ValueError
        size = 0
        group = []
        for x in iterable:
            if x is None:
                if group:
                    yield group
                group = []
                size = 0
                continue
            w = weight(x)
            k = lane(x)
            if w < 0:
                raise ValueError
            if group and (k != previous or size + w > capacity):
                yield group
                size, group = 0, []
            previous = k
            group.append(x)
            size += w
            if size >= capacity or len(group) >= max_count:
                yield group
                group, size = [], 0
        if group:
            yield group

    m.dispatch_batches = m.more.dispatch_batches = batches
