"""Statement bundles constrained by a lexical token budget"""

repo = "sqlparse"
request = """Implement sqlparse.batch_statements(sql, *, budget, barriers=()) returning lists of statement strings as produced by str on sqlparse.parse results, and Statement.batch_cost(). Cost is the number of non-whitespace, non-comment flattened tokens excluding literal semicolon punctuation. Count nested tokens as usual. Batch complete statements greedily up to inclusive budget. Oversize statements are singletons. Barriers match Statement.get_type() case-insensitively and are also singletons. Comment-only or delimiter-only statements with zero cost attach to the previous batch without changing its cost, even after a barrier. With none yet keep them pending for the first batch. All zero input yields a single batch if nonempty. Reject budget<=0 with ValueError."""
axes = [
    [
        "select 1;select 2;",
        "select 1;delete from t;select 2;",
        "select ';'; -- test\nselect a,b from t;",
        ";select 1;;",
        "/* block */",
        "select (a+b) from t;select 1;",
    ],
    [4, 3, 1, 0, 10],
    [[], ["delete"], ["SELECT"]],
    ["", ";"],
]
mutation = ["if n+cost>budget or barrier:", "if n+cost>budget:"]
anchor = [[["select 1;", "select 2;"]], [2, 2]]


def exercise(case):
    import sqlparse as s

    text, budget, barriers, suffix = case
    text += suffix
    try:
        return [
            s.batch_statements(text, budget=budget, barriers=barriers),
            [x.batch_cost() for x in s.parse(text)],
        ]
    except ValueError:
        return "invalid"


def install():
    import sqlparse as s

    def cost_of(stmt):
        return sum(
            not t.is_whitespace
            and t.ttype not in s.tokens.Comment
            and not (t.ttype in s.tokens.Punctuation and t.value == ";")
            for t in stmt.flatten()
        )

    def batches(sql, *, budget, barriers=()):
        if budget <= 0:
            raise ValueError
        names = {x.upper() for x in barriers}
        out = []
        pending = []
        n = 0
        for stmt in s.parse(sql):
            cost = cost_of(stmt)
            if not cost:
                (out[-1] if out else pending).append(str(stmt))
                continue
            barrier = stmt.get_type().upper() in names
            if n + cost > budget or barrier:
                n = 0
            if n == 0:
                out.append(pending)
                pending = []
            out[-1].append(str(stmt))
            n = budget + 1 if barrier else n + cost
        return out or ([pending] if pending else [])

    s.batch_statements = batches
    s.sql.Statement.batch_cost = cost_of
