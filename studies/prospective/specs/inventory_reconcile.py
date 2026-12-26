"""Atomic warehouse deltas with stable document identities"""

repo = "tinydb"
request = """Implement Table.apply_stock(changes, *, allow_debt=False) plus TinyDB.apply_stock(changes, *, table_name='_default', allow_debt=False) for documents with unique sku and integer qty. Consume (sku, signed integer delta) pairs once, sequentially. Absent skus start at zero. A negative intermediate balance rejects the entire batch with ValueError unless allow_debt. Leave storage and query caches unchanged on rejection. On success keep zero rows, preserve existing document IDs and unrelated fields, allocate new IDs in first-touch order without altering other tables. Return touched IDs once each in that order. Ensure cached queries and a CachingMiddleware storage see the updates."""
axes = [
    [
        [["x", 1]],
        [["x", -3], ["x", 4]],
        [["y", 0], ["x", 1], ["y", 2]],
        [["a", 1], ["z", -1]],
        [],
        [["y", 1], ["y", -1]],
    ],
    [2, 0, 8],
    [False, True],
    [False, True],
    ["stock", "_default"],
]
mutation = ["if qty<0 and not allow_debt:", "if False:"]
anchor = [[1], [[1, "x", 3, 9]], [1], True]


def exercise(case):
    from tinydb import TinyDB, where
    from tinydb.storages import MemoryStorage
    from tinydb.middlewares import CachingMiddleware

    changes, initial, debt, cache, name = case
    db = TinyDB(storage=CachingMiddleware(MemoryStorage) if cache else MemoryStorage)
    t = db.table(name)
    db.table("separate").insert({"k": 99})
    t.insert({"sku": "x", "qty": initial, "tag": 9})
    query = where("qty") > initial
    t.search(query)
    try:
        if cache:
            r = db.apply_stock(iter(changes), table_name=name, allow_debt=debt)
        else:
            r = t.apply_stock(iter(changes), allow_debt=debt)
    except ValueError:
        r = "rejected"
    return [
        r,
        [[i.doc_id, i["sku"], i["qty"], i.get("tag")] for i in t.all()],
        [i.doc_id for i in t.search(query)],
        db.table("separate").all() == [{"k": 99}],
    ]


def install():
    from tinydb import TinyDB
    from tinydb.table import Table

    def apply(t, changes, *, allow_debt=False):
        old = {d["sku"]: d for d in t.all()}
        staged = {}
        for sku, n in changes:
            qty = staged.get(sku, old.get(sku, {}).get("qty", 0)) + n
            if qty < 0 and not allow_debt:
                raise ValueError
            staged[sku] = qty
        ids = []
        for sku, n in staged.items():
            if sku in old:
                i = old[sku].doc_id
                t.update({"qty": n}, doc_ids=[i])
            else:
                i = t.insert({"sku": sku, "qty": n})
            ids.append(i)
        return ids

    Table.apply_stock = apply
    TinyDB.apply_stock = (
        lambda db, changes, *, table_name="_default", allow_debt=False: apply(
            db.table(table_name), changes, allow_debt=allow_debt
        )
    )
