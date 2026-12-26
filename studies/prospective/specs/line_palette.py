"""Line-local review badges in highlighted code"""

repo = "pygments"
request = """Implement a Pygments filter registered as 'linepalette', usable through Lexer.add_filter and get_filter_by_name, and a pygments.palette_lex(code, lexer, **options) shortcut. Option words is a list of target names, perline a nonnegative integer (default 1), ignorecase bool (default False). Retag the first perline target occurrences on each physical line as Generic.Emph, preserving text. Match complete values on Name or its descendants only. A newline inside any token resets the budget. Never split or combine tokens. Reset per stream. The shortcut operates after existing filters and must not install a filter on the caller's lexer."""
axes = [
    ["x = x + 2", "X=x\nx=x", "x = '''z\nx''' + x", "p.x = x # x", "x='x'; X=x"],
    [["x"], ["x", "X"], ["p"]],
    [1, 0, 2],
    [False, True],
]
mutation = ["if '\\n' in val:", "if False:"]
anchor = [[["x"], ["x"]], True, True]


def exercise(case):
    import pygments as p
    from pygments.lexers import PythonLexer
    from pygments.token import Generic

    src, words, limit, fold = case
    kw = dict(words=words, perline=limit, ignorecase=fold)
    lex = PythonLexer()
    a = list(p.palette_lex(src, lex, **kw))
    clean = list(p.lex(src, lex))
    lex.add_filter("linepalette", **kw)
    b = list(p.lex(src, lex))
    return [
        [[v for t, v in rows if t is Generic.Emph] for rows in (a, b)],
        clean == list(p.lex(src, PythonLexer())),
        a == list(p.lex(src, lex))
        and "".join(v for t, v in a) == "".join(v for t, v in clean),
    ]


def install():
    import pygments as p
    from pygments.filters import FILTERS
    from pygments.filter import Filter
    from pygments.token import Name, Generic

    class Palette(Filter):
        def filter(self, lexer, stream):
            def key(s):
                return s.casefold() if self.options.get("ignorecase") else s

            targets = set(map(key, self.options["words"]))
            count = 0
            for t, val in stream:
                if (
                    t in Name
                    and key(val) in targets
                    and count < self.options.get("perline", 1)
                ):
                    count += 1
                    t = Generic.Emph
                if "\n" in val:
                    count = 0
                yield t, val

    FILTERS["linepalette"] = Palette
    p.palette_lex = lambda code, lexer, **options: Palette(**options).filter(
        lexer, p.lex(code, lexer)
    )
