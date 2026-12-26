"""Variant rollout headers across proxy hops"""

repo = "werkzeug"
request = """Add Headers.roll_vary(edits, *, ceiling=4) returning an independent Headers copy, plus Response.roll_vary(edits, *, ceiling=4) replacing its headers and returning self. Combine all Vary lines, splitting commas and stripping spaces. Ignore empty terms and deduplicate case-insensitively, keeping first casing and order. Apply string edits sequentially: '-' prefix removes a term, '=' clears everything, otherwise append one name. Strip whitespace around edits and names. A '*' term absorbs existing names and ignores further edits except '='. Only after ALL edits, collapse to '*' if there are more than ceiling names. A negative ceiling raises ValueError before changes. Replace all Vary fields with one joined by comma-space at the end, or none if empty. Other headers, duplicates and body survive."""
axes = [
    [["Origin"], ["X, Y", "x, Z"], ["*", "Y"], [], ["  ,Cache,Cache"]],
    [
        ["Host"],
        ["-X", "x", "Y"],
        ["=", "A", "a"],
        ["X", "*", "-X"],
        ["= ", " A ", " -A "],
        ["-Origin"],
    ],
    [4, 0, 1, -1],
    [False, True],
]
mutation = ["len(names)>ceiling", "len(names)>=ceiling"]
anchor = [["Origin, Host"], ["a", "b"], True, True]


def exercise(case):
    from werkzeug.wrappers import Response
    from werkzeug.datastructures import Headers

    old, edits, cap, extra = case
    h = Headers([("X-Note", "a")] + [("Vary", v) for v in old] + [("X-Note", "b")])
    if extra:
        h.add("vary", "Cookie")
    r = Response("body", headers=h.copy())
    before = list(h)
    try:
        y = h.roll_vary(edits, ceiling=cap)
        same = r.roll_vary(edits, ceiling=cap) is r
        return [
            y.getlist("Vary"),
            y.getlist("X-Note"),
            same
            and r.headers.getlist("Vary") == y.getlist("Vary")
            and r.get_data() == b"body",
            before == list(h),
        ]
    except ValueError:
        return ["invalid", before == list(h)]


def install():
    from werkzeug.wrappers import Response
    from werkzeug.datastructures import Headers

    def roll(h, edits, *, ceiling=4):
        if ceiling < 0:
            raise ValueError
        names = {}
        for item in [v for line in h.getlist("Vary") for v in line.split(",")] + edits:
            token = item.strip()
            if token == "=":
                names.clear()
            elif "*" in names:
                continue
            elif token == "*":
                names = {"*": "*"}
            elif token.startswith("-"):
                names.pop(token[1:].strip().lower(), None)
            elif token:
                names.setdefault(token.lower(), token)
        out = h.copy()
        out.remove("Vary")
        if names:
            out.add("Vary", "*" if len(names) > ceiling else ", ".join(names.values()))
        return out

    def update(r, edits, **kw):
        r.headers = roll(r.headers, edits, **kw)
        return r

    Headers.roll_vary = roll
    Response.roll_vary = update
