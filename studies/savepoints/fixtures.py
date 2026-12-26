"""Small client programs. Each checkpoint closure is used only in positive controls."""


def click(seed):
    import click

    x = click.Group("cli", help="home")

    def new(label):
        x.add_command(
            click.Command("sync", help=label, params=[click.Option(["--" + label])])
        )

    new(seed)

    def handle():
        return x.get_command(click.Context(x), "sync")

    def append(child, label):
        child.params.append(click.Option(["--" + label]))

    def replace(label):
        del x.commands["sync"]
        new(label)

    def other(label):
        x.help = label
        handle().help = "desc" + label

    def view(cmd):
        return [p.name for p in cmd.params]

    def report():
        ctx = click.Context(x)
        cmd = x.get_command(ctx, "sync")
        return [
            x.help,
            cmd.help,
            x.list_commands(ctx),
            view(cmd),
            [p.name for p in cmd.get_params(click.Context(cmd))],
        ]

    def checkpoint():
        obj = handle()
        params, help_text, home = obj.params[:], obj.help, x.help

        def restore():
            x.commands["sync"] = obj
            obj.params[:] = params
            obj.help = help_text
            x.help = home

        return restore

    return x, click, handle, append, replace, other, view, report, checkpoint


def markdown_it(seed):
    import markdown_it
    from markdown_it.token import Token

    x = markdown_it.MarkdownIt().parse("base")[1]

    def new(label):
        return Token("text", "", 0, content=label, meta={"marks": [label]})

    x.children = [new(seed)]

    def handle():
        return x.children[0].meta["marks"]

    def append(obj, label):
        obj.append(label)

    def replace(label):
        x.children[:] = [new(label)]

    def other(label):
        x.attrSet("data-review", label)
        x.children[0].content = label

    def report():
        return [x.attrGet("data-review"), x.children[0].content, list(handle())]

    def checkpoint():
        child = x.children[0]
        text, marks, attrs = child.content, handle()[:], x.attrs.copy()

        def restore():
            x.children[:] = [child]
            child.content = text
            handle()[:] = marks
            x.attrs.clear()
            x.attrs.update(attrs)

        return restore

    return x, markdown_it, handle, append, replace, other, list, report, checkpoint


def networkx(seed):
    import networkx as nx

    x = nx.MultiDiGraph()
    x.add_edge("a", "b", key="fast", stops=[seed], cost=1)
    x.add_edge("a", "b", key="slow", cost=9)

    def handle():
        return x["a"]["b"]["fast"]["stops"]

    def append(obj, label):
        obj.append(label)

    def replace(label):
        x.remove_edge("a", "b", "fast")
        x.add_edge("a", "b", key="fast", stops=[label], cost=4)

    def other(label):
        x.add_edge("b", label, key="tail", cost=1)
        x.edges["a", "b", "fast"]["cost"] += 1

    def report():
        return [
            list(x),
            list(handle()),
            list(x["a"]["b"]),
            x.in_degree("b"),
            nx.single_source_dijkstra_path_length(x, "a", weight="cost"),
        ]

    def checkpoint():
        import copy

        original, values = handle(), list(handle())
        backup = copy.deepcopy(x)

        def restore():
            x.clear()
            x.add_nodes_from(backup.nodes)
            x.add_edges_from(copy.deepcopy(list(backup.edges(keys=True, data=True))))
            original[:] = values
            x["a"]["b"]["fast"]["stops"] = original

        return restore

    return x, nx, handle, append, replace, other, list, report, checkpoint


def requests(seed):
    import requests

    x = requests.Session()

    def callback(label):
        def f(r):
            return r

        f.marker = label
        return f

    x.hooks["response"].append(callback(seed))

    def handle():
        return x.hooks["response"]

    def append(obj, label):
        obj.append(callback(label))

    def replace(label):
        x.hooks = {"response": [callback(label)]}

    def other(label):
        x.params["q"] = label
        x.headers["X-Mode"] = label

    def view(obj):
        return [f.marker for f in obj]

    def report():
        r = x.prepare_request(requests.Request("GET", "https://unit.test/a"))
        return [r.url, r.headers.get("X-Mode"), view(r.hooks["response"])]

    def checkpoint():
        old, values = handle(), handle()[:]
        params, headers = x.params.copy(), x.headers.copy()

        def restore():
            old[:] = values
            x.hooks = {"response": old}
            x.params = params.copy()
            x.headers = headers.copy()

        return restore

    return x, requests, handle, append, replace, other, view, report, checkpoint


def rich(seed):
    import rich
    from rich.text import Text, Span

    x = Text(seed)

    def mark(label):
        return Span(0, 1, "link https://unit.test/" + label)

    x.spans.append(mark(seed))

    def handle():
        return x.spans

    def append(obj, label):
        obj.append(mark(label))

    def replace(label):
        x.spans = [mark(label)]

    def other(label):
        x.append(label)
        x.end = label

    def view(obj):
        return [s.style for s in obj]

    def report():
        return [x.plain, len(x), x.cell_len, x.end, view(x.copy().spans)]

    def checkpoint():
        old, values = handle(), handle()[:]
        text, end = x.plain, x.end

        def restore():
            x.plain = text
            x.end = end
            x._spans = old
            old[:] = values

        return restore

    return x, rich, handle, append, replace, other, view, report, checkpoint


def pygments(seed):
    import pygments
    from pygments.lexers import TextLexer
    from pygments.filter import Filter

    class Suffix(Filter):
        def filter(self, lexer, stream):
            for kind, text in stream:
                yield kind, text + "-".join(self.options["tags"])

    x = TextLexer()
    x.add_filter(Suffix(tags=[seed]))

    def handle():
        return x.filters[0].options["tags"]

    def append(obj, label):
        obj.append(label)

    def replace(label):
        x.filters = [Suffix(tags=[label])]

    def other(label):
        x.add_filter(Suffix(tags=[label]))
        x.options["key"] = label

    def report():
        return [
            x.options.get("key"),
            [text for kind, text in pygments.lex("test", x)],
            list(handle()),
        ]

    def checkpoint():
        filters, opts = x.filters[:], x.options.copy()
        tags, values = handle(), handle()[:]

        def restore():
            x.filters = filters[:]
            x.options = opts.copy()
            tags[:] = values

        return restore

    return x, pygments, handle, append, replace, other, list, report, checkpoint


def sqlparse(seed):
    import sqlparse
    from sqlparse.sql import Identifier, Token
    from sqlparse.tokens import Name

    x = sqlparse.parse("select " + seed)[0]

    def handle():
        return x.tokens[2]

    def append(obj, label):
        tok = Token(Name, label)
        obj.insert_after(obj.tokens[-1], tok)

    def replace(label):
        new = Identifier([Token(Name, label)])
        new.parent = x
        x.tokens[2] = new

    def other(label):
        x.insert_after(x.tokens[-1], Token(Name, label))

    def view(obj):
        return [t.value for t in obj.flatten()]

    def report():
        return [
            str(x),
            view(handle()),
            handle().parent is x,
            all(t.parent is handle() for t in handle().flatten()),
        ]

    def checkpoint():
        whole, child = x.tokens[:], handle().tokens[:]

        def restore():
            x.tokens[:] = whole
            handle().tokens[:] = child

        return restore

    return x, sqlparse, handle, append, replace, other, view, report, checkpoint


def tomlkit(seed):
    import tomlkit as toml

    x = toml.parse('# app\n[service]\ntags = ["' + seed + '"] # keep\nport = 2\n')

    def handle():
        return x["service"]["tags"]

    def append(obj, label):
        obj.append(label)

    def replace(label):
        x["service"]["tags"] = [label]

    def other(label):
        x["service"]["port"] = len(label) + 8
        x["service"]["health"] = label

    def report():
        text = toml.dumps(x)
        return [text, toml.parse(text).unwrap()]

    def checkpoint():
        import copy

        # Preserve item identity as well as TOMLKit's token/trivia state.
        tags = handle()
        previous = copy.deepcopy(tags)
        old = toml.dumps(x)

        def restore():
            tags.clear()
            tags.extend(list(previous))
            restored = toml.parse(old)
            x["service"] = restored["service"]
            x["service"]["tags"] = tags

        return restore

    return x, toml, handle, append, replace, other, list, report, checkpoint


def werkzeug(seed):
    import werkzeug
    from werkzeug.datastructures import MultiDict

    x = MultiDict([("q", seed), ("aux", "init")])

    def handle():
        return x.setlistdefault("q")

    def append(obj, label):
        obj.append(label)

    def replace(label):
        x.poplist("q")
        x.setlist("q", [label])

    def other(label):
        x.add("aux", label)

    def report():
        return [list(x.items(multi=True)), x.getlist("q"), x.to_dict()]

    def checkpoint():
        items = [(k, v, v[:]) for k, v in dict.items(x)]

        def restore():
            dict.clear(x)
            for k, v, values in items:
                v[:] = values
                dict.__setitem__(x, k, v)

        return restore

    return x, werkzeug, handle, append, replace, other, list, report, checkpoint


def tinydb(seed):
    import tinydb
    from tinydb.storages import MemoryStorage

    x = tinydb.TinyDB(storage=MemoryStorage)

    def handle():
        return x.table("jobs")

    def append(obj, label):
        obj.insert({"job": label, "open": True})

    append(handle(), seed)

    def replace(label):
        x.drop_table("jobs")
        append(handle(), label)

    def other(label):
        x.table("meta").insert({"key": label})

    def view(obj):
        return [d["job"] for d in obj.search(tinydb.where("open") == True)]

    def report():
        return [
            [[d.doc_id, d["job"]] for d in handle().all()],
            view(handle()),
            [d["key"] for d in x.table("meta").all()],
        ]

    def checkpoint():
        import copy

        saved = copy.deepcopy(x.storage.read())
        tables = {k: (v, v._next_id) for k, v in x._tables.items()}

        def restore():
            x.storage.write(copy.deepcopy(saved))
            x._tables.clear()
            for k, (t, next_id) in tables.items():
                t._next_id = next_id
                t.clear_cache()
                x._tables[k] = t

        return restore

    return x, tinydb, handle, append, replace, other, view, report, checkpoint
