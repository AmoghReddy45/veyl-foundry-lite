"""Scoped heading registry from the token stream"""

repo = "markdown_it"
request = """Support MarkdownIt's existing options for heading_registry=True and heading_depth (default 6). During parse, only heading_open at or above the configured cutoff (numeric level <= depth) gets an id. Build the label from following inline children by concatenating text and code_inline content only. Lowercase, replace maximal non-ASCII-alphanumeric runs by hyphens, trim, fallback 'section'. On collision append -2, -3 etc testing the whole set. Reserve env['reserved_ids'] first (never mutate it). Replace env['heading_ids'] with emitted ids, fresh on every parse. Rendering from the same parser must produce the same ids on headings and preserve formatting. Ignore disabled option, fenced content and inline-only parsing."""
axes = [
    [
        "# Hello World",
        "## *Hi* `Me`\n\n# Hi Me",
        "### !\n\n## !!",
        "# A-2\n\n## A\n\n# A",
        "~~~\n# A\n~~~\n\nA\n=",
    ],
    [6, 1, 2, 0],
    [[], ["a", "a-2"], ["section", "hi-me"]],
    [True, False],
]
mutation = ["set(env.get('reserved_ids',[]))", "set()"]
anchor = [["hello-world"], ["hello-world"], True, True]


def exercise(case):
    from markdown_it import MarkdownIt
    import re

    src, depth, blocked, enabled = case
    m = MarkdownIt("commonmark", {"heading_registry": enabled, "heading_depth": depth})
    env = {"reserved_ids": blocked[:]}
    m.parse("# A", env)
    tokens = m.parse(src, env)
    ids = [t.attrGet("id") for t in tokens if t.type == "heading_open"]
    saved = env.get("heading_ids")
    html = m.render(src, env)
    return [
        ids,
        saved,
        re.findall(r'<h[1-6] id="([^"]+)"', html) == [i for i in ids if i],
        env["reserved_ids"] == blocked,
    ]


def install():
    from markdown_it import MarkdownIt
    import re

    old = MarkdownIt.parse

    def parse(self, src, env=None):
        if env is None:
            env = {}
        tokens = old(self, src, env)
        if self.options.get("heading_registry"):
            ids = env["heading_ids"] = []
            used = set(env.get("reserved_ids", []))
            for i, t in enumerate(tokens):
                if t.type != "heading_open" or int(t.tag[1]) > self.options.get(
                    "heading_depth", 6
                ):
                    continue
                title = "".join(
                    a.content
                    for a in tokens[i + 1].children
                    if a.type in ("text", "code_inline")
                )
                base = re.sub("[^a-z0-9]+", "-", title.lower()).strip("-") or "section"
                value = base
                n = 2
                while value in used:
                    value = base + "-" + str(n)
                    n += 1
                used.add(value)
                ids.append(value)
                t.attrSet("id", value)
        return tokens

    MarkdownIt.parse = parse
