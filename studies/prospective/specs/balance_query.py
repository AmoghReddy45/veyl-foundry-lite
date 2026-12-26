"""Resettable running balances under interpreter options"""

repo = "jmespath"
request = """Add the JMESPath built-in running_net(array, &expr) and integer Options(net_floor=None) controlling its running lower bound. Evaluate the expression per row. Start at zero. Add numbers, ignoring null/missing and booleans, reset to zero on the exact string 'reset'. On any other non-number retain the balance but emit null at that position. After every input including ignored values and resets clamp to the floor if provided, even when above zero. Emit a number per position except invalid ones. Support pipes, compiled and direct execution. Options must not affect another invocation of a cached expression."""
axes = [
    [
        [2, 3],
        [1, -5, 2, "reset", -4],
        [True, 1, False, None, 3],
        ["oops", -2, 0.5],
        [],
        [None, 3, "reset", True],
    ],
    [None, 0, -1, 2],
    [False, True],
    ["x", "@"],
]
mutation = ["total=max(floor,total)", "total=total"]
anchor = [[2, 5], True, [2, 5]]


def exercise(case):
    import jmespath as j

    values, floor, reverse, field = case
    data = (
        values if field == "@" else [{"x": v} if v is not None else {} for v in values]
    )
    q = "running_net(@, &" + field + ")" + (" | reverse(@)" if reverse else "")
    p = j.compile(q)
    r = p.search(data, options=j.Options(net_floor=floor))
    return [
        r,
        r == j.search(q, data, options=j.Options(net_floor=floor)),
        p.search(data),
    ]


def install():
    import jmespath
    from jmespath import functions as f, visitor

    class Opt(jmespath.Options):
        def __init__(self, dict_cls=None, custom_functions=None, net_floor=None):
            floor = net_floor

            class Func(f.Functions):
                @f.signature({"types": ["array"]}, {"types": ["expref"]})
                def _func_running_net(self, items, expr):
                    out = []
                    total = 0
                    for row in items:
                        x = expr.visit(expr.expression, row)
                        invalid = False
                        if type(x) in (float, int):
                            total += x
                        elif x == "reset":
                            total = 0
                        elif x is not None and not isinstance(x, bool):
                            invalid = True
                        if floor is not None:
                            total = max(floor, total)
                        out.append(None if invalid else total)
                    return out

            super().__init__(dict_cls, custom_functions or Func())

    jmespath.Options = visitor.Options = Opt
