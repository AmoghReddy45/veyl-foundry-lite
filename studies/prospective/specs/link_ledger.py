"""Endnote numbers shared by links and images"""

repo = "markdown_it"
request = """Add MarkdownIt options link_ledger (bool), ledger_images (bool), ledger_start (integer). With link_ledger enabled, annotate inline link_open tokens during both parse and parseInline, and image tokens only when ledger_images is true. Use data-ref with a decimal string starting at ledger_start (default 1). Allocate by first occurrence of each nonempty href or src after removing the #fragment. Skip pure fragments, keep query strings, leave original targets intact. Replace env['link_ledger'] on each call with the unique stripped URLs in order. render and renderInline must emit those data-ref values. No state leaks across calls or when disabled."""
axes = [
    [
        "[A](/x)",
        "[a](/x#foo) [b](/x#bar)",
        "[a](#x) ![b](/x) [c](/y)",
        "![a](/x?p=1) [b](/x?p=2) [c](/x?p=1#z)",
        "no links",
    ],
    [False, True],
    [1, 0, 10],
    [True, False],
    [False, True],
]
mutation = ["if not url:", "if False:"]
anchor = [[["/x", "1"]], ["/x"], ["1"]]


def exercise(case):
    import re
    from markdown_it import MarkdownIt

    text, images, start, enabled, inline = case
    m = MarkdownIt(
        "commonmark",
        {"link_ledger": enabled, "ledger_images": images, "ledger_start": start},
    )
    env = {}
    parse = m.parseInline if inline else m.parse
    parse("[old](/previous)", env)
    ts = parse(text, env)
    rows = [
        [t.attrGet("href") or t.attrGet("src"), t.attrGet("data-ref")]
        for p in ts
        for t in p.children or []
        if t.type in ("link_open", "image")
    ]
    html = (m.renderInline if inline else m.render)(text, env)
    return [rows, env.get("link_ledger"), re.findall('data-ref="([0-9]+)"', html)]


def install():
    from markdown_it import MarkdownIt

    def adapt(fn):
        def parse(self, src, env=None):
            if env is None:
                env = {}
            tokens = fn(self, src, env)
            if self.options.get("link_ledger"):
                urls = env["link_ledger"] = []
                for outer in tokens:
                    for child in outer.children or []:
                        if child.type == "link_open":
                            key = "href"
                        elif child.type == "image" and self.options.get(
                            "ledger_images"
                        ):
                            key = "src"
                        else:
                            continue
                        url = child.attrGet(key).split("#")[0]
                        if not url:
                            continue
                        if url not in urls:
                            urls.append(url)
                        child.attrSet(
                            "data-ref",
                            str(self.options.get("ledger_start", 1) + urls.index(url)),
                        )
            return tokens

        return parse

    MarkdownIt.parse = adapt(MarkdownIt.parse)
    MarkdownIt.parseInline = adapt(MarkdownIt.parseInline)
