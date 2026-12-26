"""Fair lease claims with cache invalidation"""

repo = "tinydb"
request = """Implement Table.claim_ready(owner, *, now, ttl, count=1) and TinyDB.claim_ready(owner, *, now, ttl, count=1, table_name='_default'). Filter documents with ready <= now (absent means 0), not done, and lease_until absent or <= now (also for the current owner). Order by priority descending (default 0), ready ascending, then numeric doc_id. Round robin by lane (absent means '') in order of first appearance in this sorted list, taking one per lane each round. For the first count, set owner and lease_until=now+ttl, preserve all other fields and IDs. Return IDs in claim order. Reject count<0 or ttl<=0 up front with ValueError. Repeated calls, expired leases and cached queries must reflect updates."""
axes = [
    [
        [{"priority": 1}, {"priority": 3}],
        [{"lane": "x", "priority": 2}, {"lane": "x", "priority": 1}, {"lane": "y"}],
        [{"lease_until": 2}, {"ready": 2}, {"done": True}],
        [{"ready": 3}, {"lane": "a", "priority": 2}, {"lane": "b", "priority": 2}],
    ],
    [1, 2, 0, 4, -1],
    [1, 2, 3],
    [2, 0, 1],
]
mutation = ["d.get('lease_until',now)<=now", "d.get('lease_until',-1)<now"]
anchor = [[2], [1], [[1, "b", 5], [2, "a", 3]], [2]]


def exercise(case):
    from tinydb import TinyDB, where
    from tinydb.storages import MemoryStorage

    docs, count, now, ttl = case
    db = TinyDB(storage=MemoryStorage)
    t = db.table("jobs")
    t.insert_multiple(docs)
    q = where("owner") == "a"
    t.search(q)
    try:
        first = db.claim_ready("a", now=now, ttl=ttl, count=count, table_name="jobs")
        second = t.claim_ready("b", now=now + 1, ttl=3, count=count)
    except ValueError:
        first = second = "invalid"
    return [
        first,
        second,
        [[d.doc_id, d.get("owner"), d.get("lease_until")] for d in t.all()],
        [d.doc_id for d in t.search(q)],
    ]


def install():
    from tinydb import TinyDB
    from tinydb.table import Table

    def claim(t, owner, *, now, ttl, count=1):
        if ttl <= 0 or count < 0:
            raise ValueError
        eligible = [
            d
            for d in t.all()
            if d.get("ready", 0) <= now
            and not d.get("done")
            and d.get("lease_until", now) <= now
        ]
        eligible.sort(
            key=lambda d: (-d.get("priority", 0), d.get("ready", 0), d.doc_id)
        )
        lanes = {}
        for d in eligible:
            lanes.setdefault(d.get("lane", ""), []).append(d.doc_id)
        ids = [
            items[i]
            for i in range(len(eligible))
            for items in lanes.values()
            if i < len(items)
        ][:count]
        if ids:
            t.update(dict(owner=owner, lease_until=now + ttl), doc_ids=ids)
        return ids

    Table.claim_ready = claim
    TinyDB.claim_ready = lambda db, owner, *, table_name="_default", **kw: claim(
        db.table(table_name), owner, **kw
    )
