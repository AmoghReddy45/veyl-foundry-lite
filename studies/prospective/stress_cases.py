"""Exploratory post-ceiling contract examples. One exercise per request."""

CASES = {}


def expected(value):
    def register(fn):
        CASES[fn.__name__] = fn, value
        return fn

    return register


@expected([[3, None, None, 5, 3, 3, 3], [0, None, None, 2, 0, 0, -5]])
def balance_query():
    """A nested lookup returns an object and a list before a valid credit."""
    import jmespath as j

    q = j.compile("running_net(@,&data.x)")
    rows = [{"data": {"x": v}} for v in (False, {}, [2], 2, "reset", None, -5)]
    return [q.search(rows, options=j.Options(net_floor=f)) for f in (3, None)]


@expected(
    [[[0, 2], [1, 3], [4], [5], [6], [7]], [[0], [1], [2], [3], [4], [5], [6], [7]]]
)
def bucket_query():
    """Switch the gap on one compiled query with mixed numeric and boolean keys."""
    import jmespath as j

    q = j.compile("group_runs(@,&@) | [*].indices")
    data = [False, 0, False, 0.0, None, True, 1, False]
    return [q.search(data, options=j.Options(run_gap=k)) for k in (1, 0)]


@expected([["a-3", "a-2-2", "section-2"], ["a-3"], ["a", "a-2", "section"], ["a-3"]])
def heading_registry():
    """Combine reserved suffixes, repeated parses, punctuation and inline-only parsing."""
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark", {"heading_registry": True})
    env = {"reserved_ids": ["a", "a-2", "section"]}
    parser.parse("# [A](x)\n\n## A_2\n\n!!!\n---", env)
    old = env["heading_ids"]
    parser.parse("# A", env)
    latest = env["heading_ids"]
    parser.parseInline("# B", env)
    return [old, latest, env["reserved_ids"], env["heading_ids"]]


@expected(
    [
        [["/dest#s", "2"], ["/img#c", "3"], ["/img", "3"], ["#here", None], ["", None]],
        ["/dest", "/img"],
    ]
)
def link_ledger():
    """Track an image inside a reference link followed by empty and fragment targets."""
    from markdown_it import MarkdownIt

    m = MarkdownIt(
        "commonmark", {"link_ledger": True, "ledger_images": True, "ledger_start": 2}
    )
    env = {}
    tokens = m.parse(
        "[![i](/img#c)][d] [t](/img) [h](#here) [none]()\n\n[d]: /dest#s", env
    )
    return [
        [
            [c.attrGet("src" if c.type == "image" else "href"), c.attrGet("data-ref")]
            for t in tokens
            for c in t.children or []
            if c.type in ("link_open", "image")
        ],
        env["link_ledger"],
    ]


@expected([[[0, "A"], [4, "a"], [6, "A"]], [1, 5, 7], [6, 6]])
def sliding_receipts():
    """Use value-equal list keys across case changes, suppression, retraction and reset."""
    from more_itertools import receipt_window

    seen = []
    counts = [0, 0]

    def source():
        for v in ["A", "a", "A", "-A", "a", None, "A"]:
            seen.append(v)
            yield v

    def key(v):
        counts[0] += 1
        return [v[-1].lower()]

    def retract(v):
        counts[1] += 1
        return v.startswith("-")

    output = []
    sizes = []
    for item in receipt_window(source(), horizon=1, key=key, retract=retract):
        output.append(item)
        sizes.append(len(seen))
    return [output, sizes, counts]


@expected(
    [[[0], [4], [1, 2], [0, 0]], [2, 2, 4, 7], [0, 4, 1, 2, 0, 0], [0, 4, 1, 2, 0, 0]]
)
def weighted_batches():
    """Combine oversize lookahead, equality, zero weights and an explicit flush."""
    from more_itertools import dispatch_batches

    seen = []
    weights = []
    lanes = []

    def items():
        for v in [0, 4, 1, 2, None, 0, 0]:
            seen.append(v)
            yield v

    it = dispatch_batches(
        items(),
        weight=lambda x: weights.append(x) or x,
        lane=lambda x: lanes.append(x) or ["a"],
        capacity=3,
        max_count=2,
    )
    out = []
    counts = []
    for group in it:
        out.append(group)
        counts.append(len(seen))
    return [out, counts, weights, lanes]


@expected(
    [
        ["a", 0, ["a"]],
        ["b", 0, ["b"]],
        ["x", 1, ["b", "a"]],
        ["y", 1, ["b", "a"]],
        ["z", None, []],
        ["c", None, []],
    ]
)
def regional_routes():
    """Test a directed simple graph with a zero-cost cycle, closed shortcut and missing costs."""
    import networkx as nx

    g = nx.DiGraph()
    g.add_nodes_from("abxyzc")
    g.add_edges_from([("a", "x"), ("b", "y"), ("y", "z")])
    g.add_weighted_edges_from(
        [("x", "y", 0), ("y", "x", 0), ("b", "c", 0), ("c", "z", 0)], weight="cost"
    )
    return [
        [k, *v]
        for k, v in nx.dispatch_regions(
            g, iter(["b", "a", "b", "c"]), radius=1, closed=["c"]
        ).items()
    ]


@expected([[8, ["s", "w", "t"]], [8, ["s", "a", "w", "t"]]])
def transfer_windows():
    """A later arrival at a transfer hub can win on hop count or lexical order."""
    import networkx as nx

    g = nx.DiGraph()
    for u, v, t, d in [
        ("s", "z", 0, 1),
        ("z", "w", 2, 1),
        ("s", "a", 0, 2),
        ("a", "w", 3, 2),
        ("s", "w", 5, 1),
        ("w", "t", 7, 1),
    ]:
        g.add_edge(u, v, depart=t, duration=d)
    short = nx.window_path(g, "s", "t", transfer=1, deadline=8)
    g.remove_edge("s", "w")
    return [short, nx.window_path(g, "s", "t", transfer=1, deadline=8)]


@expected([["X", "x"], ["X", "x"], True])
def line_palette():
    """Budget resets inside a multiline token emitted by a preexisting filter."""
    from pygments import palette_lex, lex
    from pygments.filter import Filter
    from pygments.lexers import TextLexer
    from pygments.token import Name, Generic, Comment

    class Rewrite(Filter):
        def filter(self, lexer, stream):
            yield Name.Attribute, "X"
            yield Name, "x"
            yield Comment, "z\n\nfoo"
            yield Name.Variable, "x"

    lexer = TextLexer()
    lexer.add_filter(Rewrite())

    def read():
        return [
            v
            for k, v in palette_lex("a", lexer, words=["x"], ignorecase=True)
            if k is Generic.Emph
        ]

    return [read(), read(), all(k is not Generic.Emph for k, v in lex("a", lexer))]


@expected(
    [
        [
            ["Token.Name", "é"],
            ["Token.Generic.Inserted", "b"],
            ["Token.Generic.Inserted", "c"],
            ["Token.Text", "d"],
        ],
        ["é", "d"],
    ]
)
def span_filter():
    """Clip and merge touching spans across a token boundary after an existing filter."""
    from pygments import span_lex
    from pygments.filter import Filter
    from pygments.lexers import TextLexer
    from pygments.token import Name, Generic, Text

    class Rewrite(Filter):
        def filter(self, lexer, stream):
            yield Name, "éb"
            yield Text, "cd"

    lexer = TextLexer()
    lexer.add_filter(Rewrite())

    def tokens(invert):
        return list(
            span_lex(
                "original",
                lexer,
                spans=[(2, 3), (1, 2), (-7, -1), (9, 20)],
                invert=invert,
            )
        )

    return [
        [[str(t), v] for t, v in tokens(False)],
        [v for t, v in tokens(True) if t is Generic.Inserted],
    ]


@expected(["https://hub.test/a?x=1&n=2&x=3&z=%26#p", "base", 0])
def dispatch_query():
    """After rotation, mutate headers and register a response hook only on the returned request."""
    from requests import Request

    p = Request(
        "GET", "https://hub.test/a?x=1&%6e=0&x=3#p", headers={"X": "base"}
    ).prepare()
    q = p.rotate_query([("n", "2"), ("z", "&")])
    q.headers["X"] = "new"
    q.register_hook("response", lambda r: r)
    return [q.url, p.headers["X"], len(p.hooks["response"])]


@expected(
    [
        {"waits": [1, 2, 3, 0], "spent": 6, "stop": None},
        {"waits": [3], "spent": 3, "stop": None},
    ]
)
def retry_ledger():
    """Ignore non-ASCII numerals and clamp a long ASCII decimal before conversion."""
    from requests import Response

    def ledger(headers):
        rows = []
        for value in headers:
            r = Response()
            r.status_code = 429
            r.headers["Retry-After"] = value
            rows.append(r)
        rows[-1].history = rows[:-1]
        return rows[-1].retry_ledger(budget=6, limit=3)

    return [ledger(["０４", "+2", " 4 ", "0"]), ledger(["9" * 4500])]


@expected(
    ["1.2.3-nightly.linux.10", "1.2.3-nightly.linux.9+build", "1.2.3-nightly.linux.10"]
)
def release_train():
    """Use a dotted prerelease channel, decimal carry, an undo and build metadata."""
    from semver import release_train

    return list(
        map(
            str,
            release_train(
                "1.2.3-nightly.linux.9+build",
                iter(["stage", "undo", "stage"]),
                channel="nightly.linux",
            ),
        )
    )


@expected([["0.5.4-rc.10+a"], ["1.0.1"]])
def version_lanes():
    """Exercise numeric prerelease precedence and build-only tiebreaks on one-shot input."""
    from semver import rollout_lanes

    def lane(base, pool):
        return list(map(str, rollout_lanes(base, iter(pool), preview=True)))

    return [
        lane("0.5.3", ["0.5.4-rc.10+b", "0.5.4-rc.2", "0.5.4-rc.10+a", "0.6.0"]),
        lane("1.0.0", ["1.0.1+x", "1.0.1+0", "1.0.1"]),
    ]


@expected(
    [
        ["$3, $4, $5, :é, :9z, $3::int, ':b';", ["a", "_k", "A7"]],
        ["select $5, $6", ["A7", "new"]],
    ]
)
def bind_rotations():
    """Discriminate ASCII names from non-ASCII and leading-digit placeholder leaves."""
    from sqlparse import number_binds

    return number_binds(
        ":a, :_k, :A7, :é, :9z, :a::int, ':b';select :A7, :new", start=3, shared=True
    )


@expected(
    [[";", ";", "select 1;", ";"], ["delete from t;", ";", ";"], ["select 3;", ";"]]
)
def sql_bundles():
    """Check repeated pending delimiters and zero-cost statements after a barrier."""
    from sqlparse import batch_statements

    return batch_statements(
        ";;select 1;;delete from t;;;select 3;;", budget=50, barriers=["DeLeTe"]
    )


@expected([True, True, True, [["a", 0], ["b", 2], ["x", 4]], True])
def inventory_reconcile():
    """Reject a partially valid batch, then succeed with cached queries and sparse IDs."""
    from tinydb import TinyDB, where
    from tinydb.storages import MemoryStorage
    from tinydb.middlewares import CachingMiddleware
    from tinydb.table import Document

    db = TinyDB(storage=CachingMiddleware(MemoryStorage))
    t = db.table("shop")
    t.insert(Document({"sku": "x", "qty": 3, "meta": [1]}, doc_id=12))
    q = where("qty") > 3
    t.search(q)
    rejected = False
    try:
        t.apply_stock(iter([("x", 3), ("b", -1)]))
    except ValueError:
        rejected = True
    unchanged = not t.search(q) and len(t) == 1 and t.get(doc_id=12)["qty"] == 3
    ids = db.apply_stock(
        iter([("b", 1), ("x", 1), ("a", 0), ("b", 1)]), table_name="shop"
    )
    docs = t.all()
    lookup = {d["sku"]: d.doc_id for d in docs}
    return [
        rejected,
        unchanged,
        ids == [lookup["b"], 12, lookup["a"]] and lookup["b"] < lookup["a"],
        sorted([[d["sku"], d["qty"]] for d in docs]),
        [d.doc_id for d in t.search(q)] == [12] and t.get(doc_id=12).get("meta") == [1],
    ]


@expected([[2, 12, 20, 10], [2, 12, 20], [10]])
def queue_claim():
    """Order numeric IDs across lanes, warm a cache and reclaim at exact expiry."""
    from tinydb import TinyDB, where
    from tinydb.storages import MemoryStorage
    from tinydb.table import Document

    db = TinyDB(storage=MemoryStorage)
    t = db.table("pool")
    for i, lane in [(10, "a"), (12, "b"), (2, "a"), (20, "c")]:
        t.insert(Document({"lane": lane}, doc_id=i))
    q = where("owner") == "a"
    t.search(q)
    a = t.claim_ready("a", now=10, ttl=2, count=4)
    t.search(q)
    b = db.claim_ready("b", now=12, ttl=1, count=3, table_name="pool")
    return [a, b, [d.doc_id for d in t.search(q)]]


@expected([{"env": {"flag": True}, "copies": [{"name": "first"}]}, True, True, True])
def config_projection():
    """Resolve an inherited array of tables and verify independent plain nested values."""
    import tomlkit as t

    text = '[profiles.base.env]\nflag = true\n[[profiles.base.copies]]\nname = "first"\n[profiles.prod]\nextends = ["base"]\n'
    doc = t.parse(text)
    a = t.resolve_profile(doc, "prod")
    b = doc.resolve_profile("prod")
    b["copies"][0]["name"] = "edit"
    b["env"]["flag"] = False
    return [
        a,
        type(a["env"]) is dict,
        type(a["copies"]) is list and type(a["copies"][0]) is dict,
        t.dumps(doc) == text,
    ]


@expected(
    [
        {"src": {"values": [4], "sub": {"x": 1}}, "dst": {"x": 2, "y": 3, "z": 4}},
        True,
        True,
        True,
    ]
)
def config_promotion():
    """Move a final scalar without a terminal newline into an earlier table with a collision."""
    import tomlkit as t

    text = "# manifest\n[dst]\nx = 1 # old\ny = 3\n[src]\nvalues = [4]\nsub.x = 1\nx = 2 # new\nz = 4"
    doc = t.parse(text)
    out = t.dumps(doc.promote_keys("src", "dst", conflict="replace"))
    return [
        t.parse(out).unwrap(),
        out.startswith("# manifest\n"),
        "# new" in out and "# old" not in out,
        t.dumps(doc) == text,
    ]


@expected([["b", "x"], ["a", "##"], ["a", ""], ["c", "########"]])
def form_overlay():
    """Combine a multi-character clear marker, its escaped form and an empty value."""
    from werkzeug.datastructures import ImmutableMultiDict as M

    base = M([("b", "x"), ("a", "1"), ("a", "2")])
    form = M([("a", "##"), ("a", "####"), ("c", "########"), ("a", "")])
    # Eight hashes are ordinary text with marker ##.
    return list(base.fold_fields(form, marker="##").items(multi=True))


@expected([["X-Note", "first"], ["X-Note", "last"], ["Vary", "new, Cookie"]])
def vary_rollup():
    """Clear an absorbing star and remove a name after temporarily exceeding the ceiling."""
    from werkzeug.datastructures import Headers

    h = Headers(
        [("vArY", "*, Old"), ("X-Note", "first"), ("Vary", "Host"), ("X-Note", "last")]
    )
    return list(
        h.roll_vary(["-*", "Ignore", "=", "new", "OLD", "Cookie", "-old"], ceiling=2)
    )


@expected(
    [
        {
            "base": {"ports": [80], "oname": "edge"},
            "a": {"ports": [80, None, 81]},
            "b": {"ports": [80], "oname": "edge"},
        },
        True,
    ]
)
def yaml_layers():
    """Combine a merge key, list append and nested deletion while preserving a sibling."""
    import yaml

    stream = "base: &service {ports: [80], oname: edge}\na: {<<: *service}\nb: *service\n---\na: {ports: [null,81], oname: null}\n"
    out = yaml.safe_layers(stream, append=True)
    out["b"]["ports"].append(999)
    independent = 999 not in out["base"]["ports"]
    out["b"]["ports"].pop()
    return [out, independent]


@expected([[{"offset": 0, "items": [{"a": 1}, {"a": 1}]}], True, True])
def yaml_manifest():
    """The reserved _carry control must never appear, even if present in defaults."""
    import yaml

    defaults = {"_carry": ["a"], "a": 1}
    out = yaml.safe_dump_manifest(iter([{}, {}]), defaults=defaults)
    return [
        list(yaml.safe_load_all(out)),
        defaults == {"_carry": ["a"], "a": 1},
        yaml.safe_dump_manifest(iter(())) == "",
    ]
