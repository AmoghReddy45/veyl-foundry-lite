"""Layered order fields with explicit reset markers"""

repo = "werkzeug"
request = """Add MultiDict.fold_fields(overlay, *, marker='~', take=2) and Request.fold_fields(*, marker='~', take=2) combining query args as base and form as overlay. Return a fresh MultiDict with keys in base order then new overlay order. For each key start with all base values. Process overlay values in order. The marker clears that key, a double marker adds one literal marker and other strings append unchanged. Remove duplicates by retaining the LAST occurrence and take the last take values per key (including base-only keys). Omit empty keys. Reject take<0 with ValueError. Work with immutable inputs, leave those inputs unchanged."""
axes = [
    [
        [["a", "1"], ["a", "2"]],
        [["a", ""], ["b", "9"], ["a", "1"]],
        [],
        [["b", "1"], ["b", "2"], ["b", "1"]],
    ],
    [
        [["a", "3"]],
        [["a", "~"], ["a", "4"], ["b", "~~"]],
        [["a", "1"], ["a", "2"], ["a", "1"]],
        [["a", "!"], ["a", "!!"], ["z", ""]],
        [["a", "~"]],
    ],
    ["~", "!"],
    [2, 1, 0, -1, 4],
]
mutation = ["if v==marker:", "if False:"]
anchor = [[["a", "2"], ["a", "3"]], True, True]


def exercise(case):
    from werkzeug.wrappers import Request
    from werkzeug.datastructures import MultiDict

    base, form, marker, take = case
    r = Request.from_values(
        method="POST", query_string=MultiDict(base), data=MultiDict(form)
    )

    def run(fn):
        try:
            return list(fn().items(multi=True))
        except ValueError:
            return "invalid"

    original = list(r.args.items(multi=True)), list(r.form.items(multi=True))
    a = run(lambda: r.fold_fields(marker=marker, take=take))
    b = run(lambda: r.args.fold_fields(r.form, marker=marker, take=take))
    return [
        a,
        a == b,
        original == (list(r.args.items(multi=True)), list(r.form.items(multi=True))),
    ]


def install():
    from werkzeug.wrappers import Request
    from werkzeug.datastructures import MultiDict

    def fold(self, overlay, *, marker="~", take=2):
        if take < 0:
            raise ValueError
        result = MultiDict()
        for k in dict.fromkeys([*self, *overlay]):
            group = self.getlist(k)
            for v in overlay.getlist(k):
                if v == marker:
                    group.clear()
                else:
                    group.append(marker if v == marker * 2 else v)
            last = list(dict.fromkeys(group[::-1]))[:take]
            for value in last[::-1]:
                result.add(k, value)
        return result

    MultiDict.fold_fields = fold
    Request.fold_fields = lambda self, **kw: fold(self.args, self.form, **kw)
