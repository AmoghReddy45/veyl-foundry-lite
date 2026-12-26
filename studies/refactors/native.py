"""Alternate projections of the annotations. Never run user or candidate source."""


def parso(source, old, new):
    import dis, types

    def compare(obj):
        for ins in dis.get_instructions(obj):
            if isinstance(ins.argval, types.CodeType):
                yield list(compare(ins.argval))
            else:
                val = ins.argval
                if (
                    ins.opname
                    in ("LOAD_GLOBAL", "LOAD_NAME", "STORE_NAME", "STORE_GLOBAL")
                    and val == old
                ):
                    val = new
                yield (ins.opname, val)

    return list(compare(compile(source, "example", "exec")))


def dotenv(source, old, new):
    from dotenv.parser import parse_stream
    from io import StringIO
    import re

    active = 0
    pairs = []
    pattern = re.compile(r"\$\{([^}:]*)(:-[^}]*)?\}")

    def resolve(m):
        if m[1] != old:
            return m[0]
        return "$" + "{" + new + (m[2] or "") + "}"

    for binding in parse_stream(StringIO(source)):
        assert not binding.error
        if binding.key is not None:
            key, val = binding.key, binding.value
            if active == 1 and val is not None:
                val = pattern.sub(resolve, val)
            if key == old:
                if not active:
                    key = new
                active += 1
            pairs.append((key, val))
    return pairs


def tomlkit(source, old, new):
    import tomllib

    data = tomllib.loads(source)
    table = data.get("tool", {})
    if old in table:
        table[new] = table.pop(old)
    return data


def sqlparse(source, old, new):
    import sqlite3

    # Compile queries only. Provide a schema containing all referenced fields.
    db = sqlite3.connect(":memory:")
    try:
        db.execute("ATTACH ':memory:' AS app")
        db.execute("ATTACH ':memory:' AS schema1")
        db.execute("ATTACH ':memory:' AS sch")
        for table in (
            "sch.a",
            "a",
            "t",
            "b",
            "x",
            "d",
            "z",
            "bar",
            "foo",
            "h",
            "other",
            "s.t",
            "app.source",
            "items",
            "schema1.badge",
            "schema1.meter",
        ):
            if table == "s.t":
                db.execute("ATTACH ':memory:' AS s")
            db.execute("create table " + table + "(x,id,badge,meter,v,y,k,key,a,i,val)")
        # Explain annotations contain human-readable aliases. Ignore only those rows.
        return [row for row in db.execute("EXPLAIN " + source) if row[1] != "Explain"]
    finally:
        db.close()


def markdown_it(source, old, new):
    from markdown_it import MarkdownIt

    env = {}
    html = MarkdownIt("commonmark").render(source, env)
    labels = [*env["references"]] + [v["label"] for v in env.get("duplicate_refs", [])]
    return html, [new.upper() if v == old.upper() else v for v in labels]


def pygments(source, old, new):
    from tree_sitter import Language, Parser
    import tree_sitter_javascript as js

    data = source.encode()
    root = Parser(Language(js.language())).parse(data).root_node
    assert not root.has_error
    changes = []

    def visit(node):
        name = node.type
        left, right = node.start_byte, node.end_byte
        value = data[left:right].decode()
        if name == "property_identifier" and value == old:
            changes.append((left, right, new))
        if (
            name
            in (
                "shorthand_property_identifier",
                "shorthand_property_identifier_pattern",
            )
            and value == old
        ):
            changes.append((left, right, new + ": " + old))
        if name == "string" and value[1:-1] == old:
            if (
                node.parent.type == "subscript_expression"
                or node.parent.child_by_field_name("key") == node
            ):
                changes.append((left + 1, right - 1, new))
        for child in node.children:
            visit(child)

    visit(root)
    for i, j, s in reversed(changes):
        data = data[:i] + s.encode() + data[j:]
    return data.decode()


def yaml(source, old, new):
    # Work with physical parser events to preserve alias references and merge keys.
    import yaml as lib

    events = iter(lib.parse(source, Loader=lib.SafeLoader))

    def walk(event, path):
        if isinstance(event, lib.MappingStartEvent):
            entries = []
            for k in events:
                if isinstance(k, lib.MappingEndEvent):
                    break
                key = k.value
                entries.append(
                    (
                        new if path == ("jobs",) and key == old else key,
                        walk(next(events), path + (key,)),
                    )
                )
            return event.anchor, entries
        if isinstance(event, lib.SequenceStartEvent):
            entries = []
            for el in events:
                if isinstance(el, lib.SequenceEndEvent):
                    break
                entries.append(walk(el, path))
            return event.anchor, entries
        if isinstance(event, lib.AliasEvent):
            return "alias", event.anchor
        return event.anchor, event.tag, event.value

    return [
        walk(next(events), ())
        for doc in events
        if isinstance(doc, lib.DocumentStartEvent)
    ]


def jmespath(source, old, new):
    import jmespath

    tree = jmespath.compile(source).parsed

    def visit(node, root):
        kind = node["type"]
        if kind == "field" and root and node["value"] == old:
            node["value"] = new
        if kind in ("identity", "current"):
            return root
        if kind in ("subexpression", "pipe", "index_expression"):
            for child in node["children"]:
                root = visit(child, root)
            return root
        for i, child in enumerate(node["children"]):
            local = kind == "expref" or (i > 0 and "projection" in kind)
            visit(child, root and not local)
        return False

    visit(tree, True)
    # Clear the expression cache as the parsed tree was modified.
    jmespath.parser.Parser.purge()
    return tree


def jinja2(source, old, new):
    import jinja2
    from jinja2 import nodes as N

    def captures(node):
        return (isinstance(node, N.Name) and node.name == old) or any(
            captures(c) for c in node.iter_child_nodes()
        )

    def block(body, bound):
        for node in body:
            walk(node, bound)
            if isinstance(node, N.Assign) and captures(node.target):
                bound = True

    def walk(node, bound):
        if isinstance(node, N.Name):
            if node.ctx == "load" and node.name == old and not bound:
                node.name = new
        elif isinstance(node, N.For):
            walk(node.iter, bound)
            inner = bound or captures(node.target)
            if node.test:
                walk(node.test, inner)
            block(node.body, inner)
            block(node.else_, bound)
        elif isinstance(node, N.With):
            for val in node.values:
                walk(val, bound)
            block(node.body, bound or any(map(captures, node.targets)))
        elif isinstance(node, N.Macro):
            block(node.body, bound or any(map(captures, node.args)))
        else:
            for child in node.iter_child_nodes():
                walk(child, bound)

    obj = jinja2.Environment().parse(source)
    block(obj.body, False)
    return repr(obj)


def tinycss2(source, old, new):
    import tinycss2 as css

    def selector(tokens):
        previous = None
        for token in tokens:
            if token.type == "comment":
                continue
            if token.type == "ident" and token.value == old and previous == ".":
                token.value = new
            if token.type == "function":
                selector(token.arguments)
            previous = getattr(token, "value", None)

    def rules(items):
        for item in items:
            if item.type == "qualified-rule":
                selector(item.prelude)
                # Only traverse explicitly nested rules in declaration bodies.
                nested = css.parse_blocks_contents(item.content)
                rules([c for c in nested if c.type == "qualified-rule"])
            elif item.type == "at-rule" and item.lower_at_keyword in (
                "supports",
                "media",
            ):
                for tok in item.prelude:
                    if tok.type == "function" and tok.lower_name == "selector":
                        selector(tok.arguments)
                rules(css.parse_rule_list(item.content))

    ast = css.parse_stylesheet(source)
    rules(ast)
    return css.serialize(ast)
