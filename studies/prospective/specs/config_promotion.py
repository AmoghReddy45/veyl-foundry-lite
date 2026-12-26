"""Promote a configuration layer without losing comments"""

repo = "tomlkit"
request = """Implement tomlkit.promote_keys(doc, source, target, *, conflict='keep') and TOMLDocument.promote_keys(source,target,*,conflict='keep'). Return an independent document copy. Work with distinct existing top-level tables. Move each direct scalar field (string, integer, bool) from source to target in source order, leaving arrays and nested tables alone. Collision modes keep (leave that field at source), replace (move and replace including the source inline comment), or fail (ValueError on conflict). Reject other modes before any changes. Preserve the preamble, unrelated and moved inline comments, and relative order of unrelated keys. The input must remain byte-identical and the result reparse."""
axes = [
    [
        "a = 1 # first",
        "a = 9 # first\nb = 2 # carry",
        "x = true # first\ny = [2]",
        "a = [1, 2]",
    ],
    ["z = 3", "a = 7 # old", "b = 8 # old"],
    ["keep", "replace", "fail", "other"],
    [False, True],
]
mutation = ["if mode=='keep':continue", "if False:continue"]
anchor = [{"src": {}, "dst": {"z": 3, "a": 1}}, [True, True, False, False], True, True]


def exercise(case):
    import tomlkit as t

    left, right, policy, nested = case
    text = (
        "# manifest\n[src]\n"
        + left
        + "\n"
        + ("[src.meta]\nx = 0\n" if nested else "")
        + "[dst]\n"
        + right
        + "\n"
    )
    doc = t.parse(text)
    try:
        new = t.promote_keys(doc, "src", "dst", conflict=policy)
        other = doc.promote_keys("src", "dst", conflict=policy)
        out = t.dumps(new)
        return [
            t.parse(out).unwrap(),
            [part in out for part in ["# manifest", "# first", "# carry", "# old"]],
            t.dumps(doc) == text,
            new == other and new is not doc,
        ]
    except ValueError:
        return ["invalid", t.dumps(doc) == text]


def install():
    import tomlkit as t
    from tomlkit.toml_document import TOMLDocument

    def promote(doc, source, target, *, conflict="keep"):
        mode = conflict
        if mode not in ("keep", "replace", "fail"):
            raise ValueError
        out = t.parse(t.dumps(doc))
        a, b = out[source], out[target]
        for k in list(a):
            if type(a.value.item(k).unwrap()) not in (str, int, bool):
                continue
            if k in b:
                if mode == "keep":
                    continue
                if mode == "fail":
                    raise ValueError
                del b[k]
            val = a.value.item(k)
            del a[k]
            b[k] = val
        return out

    t.promote_keys = TOMLDocument.promote_keys = promote
