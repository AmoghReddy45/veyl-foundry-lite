"""Only these instructions and one example per task go into the checkout."""

BRIEF = """Build a bounded undo/redo history for {subject}. A plugin holds live references while a user previews, commits and cancels edits. Integrate both {package}.edit_history(target, *, limit=10) and target.edit_history(*, limit=10). Each returns a fresh history h. One history owns a target at a time. Single-threaded in-memory use, no concurrent external edits or I/O.

with h.edit() as obj: yields that exact target. A successful outer scope, even if empty, records one before/after pair, drops redo, and evicts oldest pairs above limit. Reject nonpositive integer limits by ValueError at construction. Exceptions (including BaseException) revert only the failing scope and propagate unchanged. A successful nested scope belongs to its enclosing edit. Failed scopes never clear redo or spend history. h.undo() and h.redo() restore the corresponding before/after state and return True, or False without effects if unavailable. Both raise RuntimeError when called inside any edit. Undo or redo must not record a new entry. Restore snapshots of values, not references to subsequently modified state.

Keep the target itself and the live handles described below usable in place. On restoration, reattach the exact original handles for that version, restoring contents even after removal or replacement. A plugin reading an old handle must observe the restored value. A later edit through it must affect the target. Do this on exception rollback, undo and redo, including versions that first introduced a replacement. No requirements on disconnected handles until their version is restored. Preserve normal behavior outside history. {scope}"""

SPECS = {
    "click": (
        "Click Group command registries",
        "Track the group help text, direct commands, their help and option lists, including removal and rebinding a name. External handles are the Command instances returned by get_command. Support plain built-in Command, Option and Group with string names. Keep callbacks by identity. Command lookup, listing and parameter parsing must reflect the restored version.",
        """import click
x=click.Group("app")
with (h:=x.edit_history()).edit() as y:
    y.add_command(click.Command("build"))
result=[list(x.commands),h.undo(),list(x.commands)]""",
        [["build"], True, []],
    ),
    "markdown_it": (
        "markdown-it-py Token trees",
        "Track token scalar fields, attrs, meta, map and children recursively on finite trees. External handles include child Tokens and lists inside their metadata, even when replacing all children. Values are ordinary JSON-like data. Parsed and manually constructed tokens must both work.",
        """from markdown_it.token import Token
x=Token("text","",0,content="old")
h=x.edit_history()
with h.edit() as t:
    t.content="new"
result=[x.content,h.undo(),x.content]""",
        ["new", True, "old"],
    ),
    "networkx": (
        "NetworkX MultiDiGraph route editing",
        "Restore graph, node and edge data, node and edge iteration order, adjacency consistency and degree/path results on small MultiDiGraphs with string names and keys. Support removal and re-adding with the same key, and direct edits to attributes. Values are ordinary JSON-like data. External handles include mutable lists inside edge attributes. Keep graph views functional.",
        """import networkx as nx
x=nx.MultiDiGraph()
x.add_node("s")
h=x.edit_history()
with h.edit() as g:
    g.add_edge("s","t",key="one")
result=[len(x),h.undo(),list(x)]""",
        [2, True, ["s"]],
    ),
    "requests": (
        "Requests Session defaults",
        "Track session headers, params and hooks (including reassignment of those mappings), preserving header casing, order and callback identity. External handles include each event's list of hook functions. Preparing requests after restore must see the right defaults. Do not copy, close or replace adapters and other unrelated session resources.",
        """from requests import Session
x=Session()
h=x.edit_history()
with h.edit() as s:
    s.params["mode"]="new"
result=[x.params.get("mode"),h.undo(),dict(x.params)]""",
        ["new", True, {}],
    ),
    "rich": (
        "Rich Text editing",
        "Restore plain text, style, spans, end, tab size and layout options on Text with string styles. Support appending text and spans, directly editing the spans list and replacing it. The list returned by Text.spans is a live external handle. Honor Rich's usual spans setter behavior on commit. Length, cell_len and copies must remain consistent.",
        """from rich.text import Text
x=Text("old")
h=x.edit_history()
with h.edit() as t:
    t.append("!")
result=[x.plain,h.undo(),x.plain]""",
        ["old!", True, "old"],
    ),
    "pygments": (
        "Pygments Lexer filter pipelines",
        "Track lexer options, filters, their order and their options on TextLexer, including custom Filter subclasses and reassignment of the filters list. External handles include installed filter instances and lists inside filter options. Options have ordinary JSON-like values. Filter code or unrelated properties need no copying. Subsequent lexing must use the restored pipeline.",
        """from pygments.lexers import TextLexer
x=TextLexer()
h=x.edit_history()
with h.edit() as y:
    y.add_filter("codetagify")
result=[len(x.filters),h.undo(),len(x.filters)]""",
        [1, True, 0],
    ),
    "sqlparse": (
        "sqlparse Statement editing",
        "Track the ordered token tree, including insertions inside groups, direct list changes and replacements by well-formed groups. Restore token fields and parent links. External handles are Token and TokenList instances, including nested Identifier groups. Preserve statement rendering, flattening and navigation after restoration. Assume a valid tree when entering or committing an edit.",
        """import sqlparse
from sqlparse.sql import Token
from sqlparse.tokens import Name
x=sqlparse.parse("select x")[0]
h=x.edit_history()
with h.edit() as y:
    y.insert_after(y.tokens[-1],Token(Name,"y"))
result=[str(x),h.undo(),str(x)]""",
        ["select xy", True, "select x"],
    ),
    "tomlkit": (
        "TOML Kit document editing",
        "Support parsed TOMLDocument objects with normal named tables, scalar fields and arrays of strings. Preserve exact serialized TOML including order, comments, spacing and final newline when restoring each version. Handle appending to an Array, replacing it via table assignment, adding and changing scalar fields. External handles are table and Array objects obtained by indexing. Preserve normal table access and serialization after restoration.",
        """import tomlkit as t
x=t.parse("n = 1\\n")
h=x.edit_history()
with h.edit() as y:
    y["n"]=2
result=[x["n"],h.undo(),t.dumps(x)]""",
        [2, True, "n = 1\n"],
    ),
    "werkzeug": (
        "Werkzeug MultiDict form editing",
        "Support exact mutable MultiDict with string keys and values. Include multiple values per key, key order, add, poplist, setlist, setlistdefault and direct edits to previously returned lists. Those internal lists are the external handles, even when a key was removed and reintroduced. Keep flattening and multi-item iteration consistent.",
        """from werkzeug.datastructures import MultiDict
x=MultiDict([("q","a")])
h=x.edit_history()
with h.edit() as y:
    y.add("q","b")
result=[x.getlist("q"),h.undo(),x.getlist("q")]""",
        [["a", "b"], True, ["a"]],
    ),
    "tinydb": (
        "TinyDB in-memory databases",
        "Support TinyDB with MemoryStorage, multiple normal tables, inserts, updates and dropping and recreating tables. Restore documents and IDs, table membership, next-ID allocation and ordering. External handles are the Table instances obtained through db.table. Keep the same storage instance. Even prewarmed query caches must give fresh results when moving between versions. Data are ordinary JSON values.",
        """from tinydb import TinyDB
from tinydb.storages import MemoryStorage
x=TinyDB(storage=MemoryStorage)
h=x.edit_history()
with h.edit() as db:
    db.table("jobs").insert({"v":1})
result=[len(x.table("jobs")),h.undo(),len(x.table("jobs"))]""",
        [1, True, 0],
    ),
}


def jobs(pins):
    return {
        n: {
            **pin,
            "request": BRIEF.format(
                subject=subject, package=pin["package"], scope=scope
            ),
            "public": code,
            "expected": expected,
        }
        for n, pin in pins.items()
        for subject, scope, code, expected in [SPECS[n]]
    }
