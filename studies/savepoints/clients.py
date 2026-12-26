"""Ten ordinary package clients for the exploratory round-trip check."""


def networkx():
    import networkx as nx

    x = nx.MultiDiGraph()
    x.add_nodes_from("ABZ")
    x.add_edge("B", "Z", "red", line={"via": ["hub"]})
    x.add_edge("A", "Z", "blue")
    x.add_edge("B", "Z", "green")
    x.add_edge("Z", "Z", "loop")
    incoming = x.in_edges
    stops = x["B"]["Z"]["red"]["line"]["via"]

    def change():
        x["B"]["Z"]["red"]["line"]["via"].append("east")
        x.remove_node("B")
        x.add_edge("B", "Z", "red", line={"via": ["new"]})

    def view():
        path = x["B"]["Z"]["red"]["line"]["via"]
        return {
            "nodes": list(x),
            "edges": list(x.edges(keys=True)),
            "predecessors": list(x.predecessors("Z")),
            "incoming": list(x.in_edges(keys=True)),
            "cached": list(incoming(keys=True)),
            "degree": list(x.degree),
            "via": path,
            "old": path is stops,
            "shared": x.pred["Z"]["B"]["red"] is x["B"]["Z"]["red"],
        }

    return x, change, view


def requests():
    import requests
    from requests.structures import CaseInsensitiveDict

    x = requests.Session()
    x.params = {"tag": ["a", "b"], "q": "ok"}
    x.headers = CaseInsensitiveDict([("X-ID", "old"), ("Accept", "text/plain")])

    class Client:
        def read(self, *args):
            pass

    fn = Client().read
    original = x.hooks["response"]
    original.append(fn)
    adapter = x.get_adapter("https://example.invalid/")

    def change():
        x.params["tag"].append("c")
        x.params = {"tag": ["d", "e"]}
        x.headers["x-id"] = "new"
        x.hooks["response"].clear()
        x.hooks = {"response": [fn, fn]}

    def view():
        req = x.prepare_request(requests.Request("GET", "https://example.invalid/"))
        return {
            "url": req.url,
            "headers": list(req.headers.items()),
            "handlers": [f is fn for f in req.hooks["response"]],
            "original": x.hooks["response"] is original,
            "adapter": adapter is x.get_adapter(req.url),
        }

    return x, change, view


def click():
    import click

    x = click.Group("app", help="tools")
    cmd = click.Command(
        "build", callback=print, params=[click.Option(["--tag"], multiple=True)]
    )
    x.add_command(cmd)
    x.add_command(cmd, "b")
    ctx = click.Context(x)

    def change():
        target = x.get_command(ctx, "b")
        target.params.append(click.Option(["--local"], is_flag=True))
        target.help = "expanded"
        x.add_command(click.Command("build", help="new"), "build")
        x.help = "new tools"

    def view():
        b = x.get_command(ctx, "b")
        with b.make_context("b", ["--tag", "v", "--tag", "w"]) as parsed:
            return {
                "names": x.list_commands(ctx),
                "group": x.help,
                "alias": b is cmd,
                "same": b is x.get_command(ctx, "build"),
                "callback": b.callback is print,
                "command": b.help,
                "options": parsed.params,
            }

    return x, change, view


def markdown_it():
    from markdown_it import MarkdownIt

    parser = MarkdownIt()
    x = parser.parse("before *here*")[1]
    child = x.children[0]
    labels = ["id"]
    child.meta = {"annotations": [{"labels": labels}]}

    def change():
        x.children[0].meta["annotations"][0]["labels"].append("edit")
        x.children[0].attrSet("title", "x")
        x.map[0] = 2
        x.children = parser.parse("after **there**")[1].children
        x.children[0].meta = {"annotations": [{"labels": ["changed"]}]}

    def view():
        c = x.children[0]
        tags = c.meta["annotations"][0]["labels"]
        return {
            "original": c is child,
            "tags": tags,
            "attached": tags is labels,
            "attrs": c.attrs,
            "map": x.map,
            "html": parser.renderer.renderInline(x.children, parser.options, {}),
        }

    return x, change, view


def rich():
    from rich.text import Span, Text

    x = Text("文a", style="green", tab_size=4, justify="center", end="!")
    x.stylize("blue")
    before = x.spans

    def change():
        x.spans.append(Span(0, 1, "red"))
        x.append("🔥", "yellow")
        x.spans = [Span(1, 2, "bold")]
        x.end = "."
        x.tab_size = 8
        x.justify = "right"
        x.no_wrap = True
        x.overflow = "crop"
        x.style = "white"

    def view():
        return {
            "plain": x.plain,
            "size": len(x),
            "width": x.cell_len,
            "spans": x.spans,
            "attached": x.spans is before,
            "style": x.style,
            "layout": [x.justify, x.no_wrap, x.overflow, x.end, x.tab_size],
            "copy": [x.copy().plain, x.copy().spans],
        }

    return x, change, view


def pygments():
    from pygments.filter import Filter
    from pygments.lexers import TextLexer

    class Stage(Filter):
        def filter(self, lexer, stream):
            for kind, value in stream:
                yield kind, value + "".join(self.options["mark"][0]["labels"])

    x = TextLexer()
    tags = ["!"]
    f = Stage(mark=[{"labels": tags}])
    x.filters = [f, f]

    def change():
        x.filters[0].options["mark"][0]["labels"].append("?")
        x.filters = [Stage(mark=[{"labels": ["*"]}])]
        x.options["other"] = {"tags": ["new"]}

    def view():
        live = x.filters[0]
        return {
            "original": live is f,
            "labels": live.options["mark"][0]["labels"] is tags,
            "instances": [a is live for a in x.filters],
            "options": x.options,
            "text": "".join(t for _, t in x.get_tokens("abc")),
        }

    return x, change, view


def sqlparse():
    import sqlparse
    from sqlparse.tokens import Keyword, Name

    x = sqlparse.parse("select a.b as total from t")[0]
    group = x.tokens[2]
    column = group.tokens[2]

    def change():
        part = x.tokens[2].tokens[2]
        part.value = part.normalized = "other"
        x.tokens[0].__init__(Keyword.DML, "SELECT")
        x.tokens[0].parent = x
        replacement = sqlparse.parse("select t.z as qty")[0].tokens[2]
        x.tokens[2] = replacement
        replacement.parent = x

    def view():
        here = x.tokens[2]
        leaf = here.tokens[2]
        return {
            "sql": str(x),
            "alias": here.get_alias(),
            "group": here is group,
            "column": leaf is column,
            "name": leaf.match(Name, leaf.value),
            "dml": x.tokens[0].ttype is Keyword.DML,
            "parents": leaf.parent is here and here.parent is x,
            "tokens": [t.normalized for t in x.flatten()],
        }

    return x, change, view


def tomlkit():
    import tomlkit

    x = tomlkit.parse(
        '[service]  # settings\nlabels = [\n  "web", # keep\n  "db",\n] # group\nport   =   12 # old\n[service.ui]\nmode = "dark"'
    )
    table = x["service"]
    tags = table["labels"]

    def change():
        t = x["service"]
        t["labels"].append("new")
        t["labels"] = ["extra", "db"]
        t["port"] = 34
        t["region"] = "east"
        t["ui"]["mode"] = "light"

    def view():
        t = x["service"]
        return {
            "document": tomlkit.dumps(x),
            "labels": list(t["labels"]),
            "port": t["port"],
            "mode": t["ui"]["mode"],
            "table": t is table,
            "original": t["labels"] is tags,
        }

    return x, change, view


def werkzeug():
    from werkzeug.datastructures import MultiDict

    x = MultiDict([("q", "a"), ("q", "b")])
    empty = x.setlistdefault("empty")
    x.add("other", "v")
    q = x.setlistdefault("q")

    def change():
        x.setlistdefault("empty").append("v")
        x.poplist("empty")
        x.poplist("q")
        x.setlist("q", ["c", "d"])
        x.setlist("empty", [])

    def view():
        return {
            "order": list(x.keys()),
            "groups": list(x.lists()),
            "pairs": list(x.items(multi=True)),
            "q": "q" in x and x.setlistdefault("q") is q,
            "empty": "empty" in x and x.setlistdefault("empty") is empty,
        }

    return x, change, view


def tinydb():
    from tinydb import Query, TinyDB
    from tinydb.storages import MemoryStorage
    from tinydb.table import Document

    x = TinyDB(storage=MemoryStorage)
    storage = x.storage
    original = x.table("jobs")
    original.insert(Document({"meta": {"name": "old"}}, doc_id=8))
    original.insert({"meta": {"name": "old"}})
    x.table("log").insert({"ok": True})
    query = Query().meta.name == "old"
    original.search(query)

    def change():
        old = x.table("jobs")
        old.update({"meta": {"name": "changed"}})
        x.drop_table("jobs")
        x.table("jobs").insert({"meta": {"name": "new"}})
        x.table("log").insert({"ok": False})

    def view():
        t = x.table("jobs")
        return {
            "storage": x.storage is storage,
            "original": t is original,
            "jobs": [[r.doc_id, dict(r)] for r in t.all()],
            "cached": [r.doc_id for r in t.search(query)],
            "log": [r.doc_id for r in x.table("log").all()],
        }

    return x, change, view
