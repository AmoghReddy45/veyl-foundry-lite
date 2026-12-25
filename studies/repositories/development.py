from patching import PINS

DEV = {
    "packaging": dict(
        **PINS["packaging"],
        windows=[[(65, 83), (541, 553)], [(42, 58), (109, 121)]],
        request="""Improve parse diagnostics in both Marker and Requirement. Both InvalidMarker and InvalidRequirement should retain their positional ValueError arguments and string output. Instances must provide .message (plain error, default str(self)), .source and .span (both default None), accepting keyword overrides. When catching ParserSyntaxError, propagate e.message, e.source and e.span, keep the formatted original string and exception chain.""",
        public="""from packaging.markers import InvalidMarker
from packaging.requirements import Requirement,InvalidRequirement
try:
    Requirement('bad==')
except InvalidRequirement as e:
    result=[e.source, bool(e.message), bool(e.span), InvalidMarker('manual').message]""",
        expected=["bad==", True, True, "manual"],
    ),
    "python-dotenv": dict(
        **PINS["python-dotenv"],
        windows=[[(190, 236)], [(1, 39), (94, 127)]],
        request="""Fix round-trip of quoted path strings containing literal backslashes and apostrophes through set_key followed by dotenv_values. The parser currently confuses escaped backslashes before a closing quote for an escaped quote in both single and double quoted values. Keep both multiline forms working. Preserve unquoted output. make_regex accepts extra_flags.""",
        public=r"""from dotenv import set_key,dotenv_values
from pathlib import Path
p=Path("config")
values=["Z:\\", "a\\\\b", "can't"]
result=[]
for text in values:
    set_key(p, "X", text)
    result.append(dotenv_values(p)["X"]==text)""",
        expected=[True] * 3,
    ),
}
