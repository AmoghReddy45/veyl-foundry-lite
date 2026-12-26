"""Stable bind numbering over a multistatement script"""

repo = "sqlparse"
request = """Add sqlparse.number_binds(sql, *, start=1, shared=False) returning a list of (rewritten_statement_string, names) for each statement in sqlparse.parse(sql) order. Also Statement.number_binds(*, start=1) for a single independent pair. Only rewrite leaf Name.Placeholder tokens matching :identifier with ASCII letters, digits and underscore, not starting with a digit. Replace with $N. Repeated names reuse first assigned number. Return unique bare names in first-use order within that statement. Reset numbering per statement unless shared, in which case reuse one map across the script. Preserve casts, comments, quoted content, positional placeholders and all other whitespace as parsed. Reject start<1 by ValueError. Do not mutate Statement."""
axes = [
    [
        "select :x, :x;",
        "select :x;select :y,:x;",
        "select ':x', :y::int; -- :a\nselect :y",
        "update t set x=:a where b=:b and z=:a",
        "select ?, $1, :foo, ':bar'",
    ],
    [1, 3, 0],
    [False, True],
    ["", "\nselect :foo;"],
]
mutation = ["if not shared:", "if True:"]
anchor = [[["select $1, $1;", ["x"]]], ["select $1, $1;", ["x"]], True]


def exercise(case):
    import sqlparse as s

    text, start, shared, tail = case
    text += tail
    stmt = s.parse(text)[0]
    saved = str(stmt)
    try:
        rows = s.number_binds(text, start=start, shared=shared)
        pair = stmt.number_binds(start=start)
        return [rows, pair, saved == str(stmt)]
    except ValueError:
        return "invalid"


def install():
    import sqlparse as s, re

    def number(sql, *, start=1, shared=False):
        if start < 1:
            raise ValueError
        table = {}
        rows = []
        for stmt in s.parse(sql):
            if not shared:
                table.clear()
            out = []
            used = []
            for t in stmt.flatten():
                val = t.value
                if t.ttype is s.tokens.Name.Placeholder and re.fullmatch(
                    ":[A-Za-z_][A-Za-z_0-9]*", val
                ):
                    k = val[1:]
                    if k not in used:
                        used.append(k)
                    val = "$" + str(table.setdefault(k, start + len(table)))
                out.append(val)
            rows.append(("".join(out), used))
        return rows

    s.number_binds = number
    s.sql.Statement.number_binds = lambda self, **opts: number(str(self), **opts)[0]
