"""Study requests. The prompt builder receives only request, source windows and visible check."""

from patching import PINS


def task(name, windows, request, public, expected, probes, boundary, reason):
    return dict(
        **PINS[name],
        windows=windows,
        request=request,
        public=public,
        expected=expected,
        probes=probes,
        boundary=boundary,
        reason=reason,
    )


def command(available, arg):
    return f"""import click
from click.testing import CliRunner
group=click.Group(commands={{n:click.Command(n) for n in {available!r}}})
r=CliRunner().invoke(group,[{arg!r}])
result=[r.exit_code,r.output.strip().splitlines()[-1]]"""


def validate(data, opts=""):
    return (
        """from marshmallow import Schema,fields,validates,ValidationError
events=[]
class Reading(Schema):
    peak=fields.Integer(data_key='high')
    low=fields.Integer()
    @validates('peak','low')
    def nonnegative(self, value, *, data_key):
        events.append([data_key,value])
        if value<0: raise ValidationError('negative')
"""
        + f"""errors=Reading({opts}).validate({data!r},many={isinstance(data, list)})
result=[events,errors]"""
    )


def template(base, child=None, leaf=None):
    inputs = {"base": base, "child": child, "leaf": leaf}
    name = "leaf" if leaf else "child" if child else "base"
    return f"""from jinja2 import Environment,DictLoader,TemplateSyntaxError,TemplateRuntimeError
env=Environment(loader=DictLoader({inputs!r}))
try:
    result=env.get_template({name!r}).render(colors=['red','blue'])
except TemplateSyntaxError:result='syntax'
except TemplateRuntimeError:result='runtime'"""


def markup(text, fmt="xhtml", extra=False):
    modules = ["attr_list"] + (["fenced_code"] if extra else [])
    return f"""import markdown
result=markdown.markdown({text!r},extensions={modules!r},output_format={fmt!r})"""


def wrap(text, width, fold=True):
    return f"""from rich.text import Text
from rich.console import Console
result=[line.plain for line in Text({text!r}).wrap(Console(width=44),width={width},overflow={"fold" if fold else "crop"!r})]"""


def attrs(legacy=False, child=True, field=None, force=None, base=False):
    deco, factory = (
        ("attr.s(auto_attribs=True,", "attr.ib")
        if legacy
        else ("attrs.define(", "attrs.field")
    )
    extra = "" if force is None else f",force_kw_only={force}"
    return f"""import attr,attrs,inspect
@{deco}kw_only={base})
class Base:
    parent:int
@{deco}kw_only={child}{extra})
class Sub(Base):
    value:int={factory}(kw_only={field})
    other:int
result=[[p.name,p.kind.name] for p in inspect.signature(Sub).parameters.values()]"""


jobs = {
    "click": task(
        "click",
        [
            [(26, 44)],
            [(19, 40), (1936, 1962)],
            [(1, 31), (75, 104), (212, 245)],
            [(345, 377)],
        ],
        """Add public click.NoSuchCommand(UsageError) with command_name and possibilities, like NoSuchOption. Group.resolve_command must raise it for a miss with context and matching available commands. Use difflib.get_close_matches for both commands and long options. Move matching into the exceptions, accepting iterables, and pass raw options from the parser. Keep explicit messages, help, normalization and resilient parsing working. Format default messages as No such command 'typo'. and No such option '--typo'. If matches exist append Did you mean 'name'? for one, or (Did you mean one of: 'a', 'b'?) for several, sorted and quoted. Respect translations.""",
        command(["deploy", "inspect"], "deply"),
        [2, "Error: No such command 'deply'. Did you mean 'deploy'?"],
        [
            command(["import", "export", "report"], "eport"),
            command(["fetch"], "zzzzz"),
            """import click
result=click.NoSuchOption("--cod",possibilities=iter(["--code","--cold","--verbose"])).format_message()""",
            """import click
e=click.NoSuchCommand("move",message="Try again.",possibilities=["moveit","show"])
result=[e.command_name,e.format_message()]""",
            """import click
from click.testing import CliRunner
app=click.Command("go",params=[click.Option(["--weight"]),click.Option(["--height"])])
r=CliRunner().invoke(app,["--eight"])
result=r.output.strip().splitlines()[-1]""",
            """import click
ctx=click.Context(click.Group(),resilient_parsing=True)
result=ctx.command.resolve_command(ctx,["missing"])[:2]""",
        ],
        0,
        "More than one plausible command needs deterministic wording and order.",
    ),
    "marshmallow": task(
        "marshmallow",
        [[(69, 96), (225, 280)], [(5, 29), (1117, 1169)]],
        """Enable @validates('a','b',...) on marshmallow schemas. Store the field_names tuple in hook metadata. During load or validate, dispatch the validator separately for every named field with data_key as a keyword (external field key, default field name). Preserve attribute mapping, missing and excluded field handling, errors for undeclared names, indexed errors, validation of single and many inputs, and removal of invalid values. Single-name hooks now also receive data_key.""",
        validate({"high": 5, "low": 2}),
        [[["high", 5], ["low", 2]], {}],
        [
            validate([{"high": 1, "low": -2}, {"high": -3, "low": 0}]),
            validate({"low": 6}, "exclude=('peak',)"),
            validate({"high": -8}),
            """from marshmallow import Schema,fields,validates
class S(Schema):
    x=fields.Int()
    @validates('x','y')
    def ok(self,value,**kw):pass
try:result=S().load({'x':1})
except ValueError as e:result=str(e)""",
            """from marshmallow import Schema,fields,validates
calls=[]
class S(Schema):
    x=fields.Int(attribute='actual',data_key='external')
    @validates('x')
    def record(self,value,**kw):calls.append([value,kw])
result=[S().load({'external':9}),calls]""",
            validate([{}, {"high": 5}]),
        ],
        0,
        "Errors must follow each row and external field in a collection.",
    ),
    "jinja": task(
        "jinja",
        [[(745, 816)], [(329, 360)], [(245, 276)]],
        """Implement required template blocks end to end. Allow {% block content required %} and scoped required in that order. Add required to the Block AST. Only whitespace and comments may occur inside a required block, reject other content with a template syntax error. A required block must be overridden, possibly via indirect inheritance. At render time raise TemplateRuntimeError with Required block 'content' not found when there is no override in context.blocks (the base function counts as one). Existing scoped, async and optional blocks must continue to work. TemplateRuntimeError is available in generated modules.""",
        template("before{% block body required %} {% endblock %}after"),
        "runtime",
        [
            template("{% block a required %}x{% endblock %}"),
            template(
                "{% block a required %}{# note #}{% endblock %}",
                "{% extends 'base' %}",
                "{% extends 'child' %}{% block a %}leaf{% endblock %}",
            ),
            template(
                "{% for x in colors %}{% block tag scoped required %} {% endblock %}{% endfor %}",
                "{% extends 'base' %}{% block tag %}{{ x }}{% endblock %}",
            ),
            template("{% block a required scoped %}{% endblock %}"),
            template("{% block a required %}{% endblock %}", "{% extends 'base' %}"),
            template("{% block a %}plain{% endblock %}"),
        ],
        1,
        "A grandchild can supply the first override.",
    ),
    "markdown": task(
        "markdown",
        [[(23, 93), (173, 204)], [(166, 201)], [(47, 63), (144, 182)], [(465, 490)]],
        """Preserve the distinction between a bare attribute and an explicit value equal to its name through the attr_list scanner, tree processing, HTML/XHTML serialization and fenced_code. Return None for bare values. Serialize None as bare without escaping it. Explicit key=key stays quoted except known HTML booleans in HTML mode. In attr_list assignment, store known booleans as key=key according to the output format, so XHTML still expands its booleans. Keep fenced code flags as key=key. Preserve classes, IDs and escaping. HTML boolean names: allowfullscreen async autofocus autoplay checked controls default defer disabled formnovalidate hidden inert ismap itemscope loop multiple muted nomodule novalidate open playsinline readonly required reversed selected. XHTML: checked compact declare defer disabled ismap multiple noresize noshade nowrap readonly selected. download is not boolean.""",
        markup("[notes](book){download}"),
        '<p><a download href="book">notes</a></p>',
        [
            markup("[save](x){download=download}", "html"),
            markup("# Section {hidden checked}"),
            markup("# Section {hidden checked}", "html"),
            markup("**note**{data-card title='two words'}", "html"),
            markup("``` { .lang custom }\nbody\n```", "html", True),
            """from markdown.extensions.attr_list import get_attrs_and_remainder
result=get_attrs_and_remainder("mode checked item=a #doc .small")""",
        ],
        0,
        "A literal filename equal to its key must survive HTML rendering.",
    ),
    "rich": task(
        "rich",
        [[(1, 55)], [(1, 25), (116, 149)]],
        """Fix wrapping when text contains wide characters. rich.cells.chop_cells(text, width) should split left to right into strings fitting the display-cell budget without reversing, dropping, padding or splitting characters. Remove old position and max_size arguments. Update rich._wrap.divide_line to consume forward chunks with the new API and produce correct Python character offsets. Long words fold on a fresh line, subsequent words use remaining room, whitespace remains accounted for, and fold=False still works. Preserve existing Text.wrap behavior for normal text.""",
        """from rich.cells import chop_cells
from rich.console import Console
from rich.text import Text
result=[chop_cells('a中b',3),[s.plain for s in Text('a中b').wrap(Console(),width=3)]]""",
        [["a中", "b"], ["a中", "b"]],
        [
            wrap("12夏日日空茶", 5),
            wrap("go abcdefgh hi", 6),
            wrap("abcde  長長長 a", 5),
            wrap("longer short", 4, False),
            wrap("abc    abcdefgh  q", 5),
            """from rich.cells import chop_cells
result=chop_cells("漢a字bc漢",width=4)""",
        ],
        1,
        "A word after a fold can fit on the final fragment's line.",
    ),
    "attrs": task(
        "attrs",
        [
            [
                (96, 126),
                (190, 210),
                (371, 460),
                (652, 698),
                (1325, 1358),
                (1444, 1480),
                (2516, 2545),
            ],
            [(20, 53), (331, 372), (411, 437), (580, 601)],
        ],
        """Align attrs.define(kw_only=True) with dataclass inheritance. Only new attributes without an explicit preference should inherit the class setting. Preserve inherited signatures and explicit field(kw_only=False). Support kw_only=None as the default in both field factories. Add force_kw_only to the decorator pipeline. When both flags are true, force all inherited and local fields including explicit false to keyword-only. Default force_kw_only=False for attrs.define and True for traditional attr.s. Carry the flags through class construction, transformation and Attribute creation, including automatic attributes. Preserve round-trip metadata and unrelated signature behavior. Runtime .py files only.""",
        attrs(field=False),
        [
            ["parent", "POSITIONAL_OR_KEYWORD"],
            ["value", "POSITIONAL_OR_KEYWORD"],
            ["other", "KEYWORD_ONLY"],
        ],
        [
            attrs(force=True, field=False),
            attrs(legacy=True, field=False),
            attrs(legacy=True, field=False, force=False),
            attrs(base=True, child=False, field=False),
            attrs(field=True, child=False),
            attrs(child=False, base=True, force=True),
        ],
        2,
        "Legacy callers need to be able to opt out of forced keyword-only inheritance.",
    ),
}
