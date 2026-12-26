"""Stable first-seen buckets in the query interpreter"""

repo = "jmespath"
request = """Add group_runs(array, &expr) as a JMESPath built-in and an Options(run_gap=0) integer allowing gaps. For each input row evaluate expr against the row. Find the most recent bucket with that key. Reuse it iff at most run_gap OTHER rows have occurred since its last member. Otherwise append a new bucket. Preserve bucket creation order. Return objects with key and indices (zero-based), including null/missing keys. Distinguish booleans from numbers while equating integer and float values. Keys here are JSON scalars. Raise ValueError on negative run_gap. Must work in compiled expressions, pipelines and with options changed between calls, with no cross-call state."""
axes = [
    [
        ["x", "x", "y"],
        ["a", "b", "a", "a", "b"],
        [True, 1, 1.0, False, 0],
        [None, "x", None],
        [],
        [1, 2, 3, 1, 2, 1],
    ],
    [0, 1, 3, -1],
    ["k", "o.k"],
    [False, True],
]
mutation = ["last[key]<i-gap-1", "last[key]<i-gap-2"]
anchor = [[{"key": "x", "indices": [0, 1]}, {"key": "y", "indices": [2]}], True]


def exercise(case):
    import jmespath as j

    values, gap, field, project = case
    data = [
        {} if x is None else ({"k": x} if field == "k" else {"o": {"k": x}})
        for x in values
    ]
    q = "group_runs(@, &" + field + ")" + (" | [*].indices" if project else "")
    p = j.compile(q)
    try:
        result = p.search(data, options=j.Options(run_gap=gap))
        p.search([], options=j.Options())
        return [result, result == j.search(q, data, options=j.Options(run_gap=gap))]
    except ValueError:
        return "invalid"


def install():
    import jmespath
    from jmespath import functions as f

    class Opt(jmespath.Options):
        def __init__(self, dict_cls=None, custom_functions=None, run_gap=0):
            if run_gap < 0:
                raise ValueError
            gap = run_gap

            class Functions(f.Functions):
                @f.signature({"types": ["array"]}, {"types": ["expref"]})
                def _func_group_runs(self, items, expr):
                    groups = []
                    last = {}
                    buckets = {}
                    for i, x in enumerate(items):
                        value = expr.visit(expr.expression, x)
                        key = (isinstance(value, bool), value)
                        if key not in last or last[key] < i - gap - 1:
                            buckets[key] = dict(key=value, indices=[])
                            groups.append(buckets[key])
                        last[key] = i
                        buckets[key]["indices"].append(i)
                    return groups

            super().__init__(dict_cls, custom_functions or Functions())

    jmespath.Options = Opt
