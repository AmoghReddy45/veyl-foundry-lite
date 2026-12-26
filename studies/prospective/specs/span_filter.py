"""Character-range highlights after lexer normalization"""

repo = "pygments"
request = """Add a filter registered as 'reviewspan' via Lexer.add_filter and get_filter_by_name. Add pygments.span_lex(code, lexer, *, spans, invert=False) returning a token iterator with that filter after any existing ones without changing the caller's lexer. spans are unsorted half-open absolute character intervals in the text emitted by the lexer. Clip negative endpoints to zero and oversized ends to stream length. Ignore reversed/empty intervals. Merge touching/overlapping ranges. Split tokens at actual coverage transitions only and retag covered segments Generic.Inserted (uncovered instead if invert). Keep original token boundaries and types elsewhere. No empty pieces. Reset offsets per stream."""
axes = [
    ["abc = 12", "z=1\nabc=2", "éabc = 'a'", "foo.x", "abcd"],
    [
        [[0, 2]],
        [[1, 3], [0, 1]],
        [[3, 8], [1, 5]],
        [[2, 2], [-3, 1], [2, 1]],
        [],
        [[4, 99]],
    ],
    [False, True],
    [False, True],
]
mutation = ["if self.options.get('invert'):", "if False:"]
anchor = [["ab"], True, True]


def exercise(case):
    import pygments as p
    from pygments.lexers import PythonLexer
    from pygments.token import Generic

    src, spans, invert, shift = case
    if shift:
        spans = [[start + 1, stop + 1] for start, stop in spans]
    kw = dict(spans=spans, invert=invert)
    lex = PythonLexer()
    before = list(p.lex(src, lex))
    a = list(p.span_lex(src, lex, **kw))
    clean = before == list(p.lex(src, lex))
    lex.add_filter("reviewspan", **kw)
    return [
        [v for t, v in a if t is Generic.Inserted],
        a == list(p.lex(src, lex)) == list(p.lex(src, lex)) and all(v for t, v in a),
        clean and "".join(v for t, v in a) == "".join(v for t, v in before),
    ]


def install():
    import pygments as p, itertools
    from pygments.filters import FILTERS
    from pygments.filter import Filter
    from pygments.token import Generic

    class Span(Filter):
        def filter(self, lexer, stream):
            def marked(i):
                value = any(a <= i < b for a, b in self.options["spans"])
                if self.options.get("invert"):
                    return not value
                return value

            pos = 0
            for t, v in stream:
                for flag, group in itertools.groupby(
                    range(pos, pos + len(v)), key=marked
                ):
                    yield (
                        Generic.Inserted if flag else t,
                        "".join(v[j - pos] for j in group),
                    )
                pos += len(v)

    FILTERS["reviewspan"] = Span
    p.span_lex = lambda code, lexer, **kw: Span(**kw).filter(lexer, p.lex(code, lexer))
