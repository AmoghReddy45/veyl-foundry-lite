"""Code-informed tests. One previously inspected session per repository."""

from corpus import expand

REVIEWED = {
    n: n + "-" + ("2" if n in {"tinycss2", "yaml", "parso"} else "1")
    for n in (
        "dotenv",
        "jinja2",
        "jmespath",
        "markdown_it",
        "parso",
        "pygments",
        "sqlparse",
        "tinycss2",
        "tomlkit",
        "yaml",
    )
}

# Six fresh tests plus six different reserved templates, each in three variants.
CASES = {
    "sqlparse": [
        "select ~.id from b ~ where ~.x=0",
        "select ~.id from (a join b as ~ on a.id=~.id)",
        "select ~.v from (b as ~)",
        "select max(~.x) from foo ~ where ~.i=~.y",
        "select ~.v from a ~, (b join x on x.id=b.id)",
        "select ~.x, (select count(*) from x as ^ where ^.v>10) from foo as ~ left join a on a.id=~.id where ~.key is not null order by ~.x",
        "SELECT ~.x FROM (a JOIN t ~ ON a.k=~.k) WHERE ~.v > 1",
        "select ~.i from ((foo as ~))",
        "select ~.* from a left join (b as ~ join x j on j.i=~.i) on a.id=~.id",
        "select (select ~.id) from (a CROSS JOIN foo AS ~)",
        "select ~.v from a ~ where exists (select 1 from (t ^ join b on b.i=^.i) where ^.k=1)",
        "select ~.k from (t a join foo as ~ on ~.i=a.i)",
    ],
    "pygments": [
        "const y = xs[0].~;",
        "label: { ^ }",
        'const f = function() {}["~"];',
        "const arr = [...xs, '^'];",
        "const o = {^x: v, §};",
        "const valueFrom = x => ({copy: x.~ + x?.['~'], s: 'x.^', nested: {§}}); /* ^ */",
        "outer: { inner: { ^ } } obj.~;",
        "const key = function show() { return 1; } [ '~' ];",
        "function f(){ show: { /* x */ ^ } return data.~; }",
        "let x = function() { return {§}; }['~'];",
        "if (flag) { again: { ^ } } else { data.~ }",
        'let result = function(x) { return x; } /* note */ ["~"] || data.~;',
    ],
    "parso": [
        "~=x\nprint(user.^,~)",
        "~=x\n@obj.^\ndef f(): return ~",
        "~=x\nasync def load():\n    return [^ async for ^ in ~]",
        "~=0\ndef f(a=~):\n    for ^ in a: print(^)",
        "~=0\ndef f():\n    def ^(): pass\n    return ^",
        "~ = records\ndef report(x=~):\n    return [entry.^ for entry in x if entry != ~]\nprint(report(~))",
        "~=None\n@pkg.sub.^\ndef run(x=~): return x",
        "~=0\ndef f():\n    async def ^(): return ^\n    return ^",
        "~=rows\nasync def use():\n    return {^.k: ^ async for ^ in ~ if ^}",
        "~=1\nasync def f():\n    async with lock() as ^:\n        return ^",
        "~=1\ndef f():\n    ^x=~\n    return ^x",
        "~=xs\nresult = tuple(^ for ^ in ~ if getattr(^,'^'))",
    ],
    "jinja2": [
        "{{ ~ }}{{ account.^ }}",
        "{% macro f(x) %}{{ x }}{{ ~ }}{% endmacro %}",
        "{% for ^ in ~ %}{{ ^ }}{% else %}{{ ~ }}{% endfor %}",
        "{{ ~ and ~ if ~ else ~ }}",
        "{% set ^ = ( ~ or 0 ) %}{{ ^ }}",
        "{{ fn(^=~) }}{% with account=~, other=~ %}{{ account.^ }}{{ other|default(~) }}{% endwith %}",
        "{% macro f(x, y) %}{{ x }}{{ y }}{{ ~ }}{% endmacro %}{{ f(~) }}",
        "{% macro f(^) %}{{ ^ }}{% endmacro %}{{ f(~) }}",
        "{% for r in ~ %}{% with ^=r.^ %}{{ ^ }}{% endwith %}{{ ~ }}{% endfor %}",
        "{% set x = ~ %}{% with ^=x %}{{ ^ }}{% endwith %}{{ ~ }}",
        "{{ (~ | default('^')) if ~ else ~ }}",
        "{{ ~ }} {%- raw %} {{ ^ }} {% endraw -%} {{ ~ }}",
    ],
    "markdown_it": [
        "[see][~]\n\n[~]: /ok",
        "[~]: /go\n[^]→",
        "[**[^]→**] and ![^]→\n\n[~]: /x",
        "[see][~]\n\n[~]: /go",
        "## [^]→ ###\n\n[~]: /test",
        "> [see][~] and `[^]`\n>\n> ![^][÷] plus [^](/a) with [x][~] in text\n\n[~]: /yes",
        "[~]: /ok\n[go][~]",
        "[~]: /url\n[other]: /two\nSee [^]→",
        "> [~]: /x\n> ![label][~]",
        "[x][~] and [^]→\n\n[~]: /url",
        "### [^][÷] and [x][~] ###\n\n[~]: /d",
        "1. [~]: /x\n   [^]→",
    ],
    "jmespath": [
        "@.~ || other.^",
        "(@ | @) | ~.^",
        "users[*].^ || @.~",
        "map(&^.x, @.~) | [0].^",
        "~.x || {^: ~}",
        "length(~[?^ == '^']) > `0` && (map(&^.label, @.~) | [0])",
        "(@ | @ | @).~",
        "foo | (@ | ^.^)",
        "~.*.foo | [^, @.^]",
        "{^: [@.~, ~], y: map(&^, @.~)}",
        "~.foo && ([~][0] || ~)",
        "@ | sort_by(~, &^) | [].^",
    ],
    "dotenv": [
        "~ = x\nX=${~}:$^",
        '~=a\nexport X="\\n${~}/${~}"',
        "'~'=a\nx=${~:-other} # ${^}",
        "~=x\nB=  # ${~}",
        "~='v'\na=\n^=b\nB=${^}",
        "export ~='value'\nA=\"line one\n${~} and ${~:-seed}\"\nexport ^=${~}\nX=${^}",
        '~=z\nA="\\t\\n${~}"',
        "~ = v\nA= # ${~}\nB=${~}",
        "export '~'=hi\nZ=abc#${~} # ${^}",
        "~=\nexport other=${~:-fallback}",
        "~\nX=\"# ${~}\"\n'=other'=${~}",
        '~ = "v"\nA="${~}\\n${~}"\nB=${~}',
    ],
    "yaml": [
        "jobs: { ~: 3 }",
        "jobs: [ { &^ '~': z } ]",
        "jobs: [ [ {~: ok} ] ]",
        "'jobs':\n  ? !!str ~\n  : x",
        "jobs: &^ { ~: y }",
        "jobs: [{ x: { ^: 2 } }, { '~': 1, rows: [ { ^: true } ] }] # ^",
        "jobs:\n  - &entry {~: y}\n  - *entry",
        "jobs: { &k !!str '~': x, b: *k }",
        "jobs: {~: {jobs: {^: 0}}}",
        "'jobs': [{ '~': z }, [ [ {~: t} ] ]]",
        "jobs: [{~: 1}]\n---\njobs: {~: 0}",
        "jobs:\n  - ~: |-\n      ^: no",
    ],
    "tomlkit": [
        "[tool.~]\nval=0",
        "tool = { '~'.k=1, ~.x=3 }",
        "['tool'.~.x]\n^ = 0",
        "tool.~.x = [ {^=0} ]",
        "[[tool.~.a]]\n^ = '^'",
        "desc='''extra\n[tool.^]\n'''\n[tool.~]\n^ = 2\n[tool.~.nested]\nvalue=0",
        "tool.~.dict = { ^ = {x=2} }",
        "tool = { ~ = [{x=1},{x=2}] }",
        "[tool.~.k]\nx=1\n[tool.~.other]\nx=2",
        "tool = { ~.a=1, '~'.b = 2 }",
        "[[tool.~.a]]\n^=2\n[[tool.~.a]]\n^=4",
        "tool . '~' . x = '^'\nother.tool.^ = 1",
    ],
    "tinycss2": [
        ".~.x{ color:red }",
        ":is( .~, .x) { --x:.^; }",
        "@supports selector(.~) {a{ &.~ {} }}",
        ".a { &:has(.~){ --x:.^ } }",
        "@media screen { .a { &.~ {} } }",
        ".~.¤:is(.~, .x){ --v: '.^'; color: red } .container { & > .~ { display:block } }",
        "@supports selector(.~) { .~ { display:block } }",
        "@media screen { .a { & > .~ { --x: .^ } } }",
        ".a { &.¤ { & .~ { color:red } } }",
        "@supports selector(.~) { .~ { & .~ { color:red } } }",
        "@supports (display:grid) or selector(.~) { .x{} }",
        "article:is(.~,.x) { &:not(.~) { --x:'.^' } }",
    ],
}


def bank():
    return {
        n: {
            "probe": [expand(t, "badge", "freshKey", "\n") for t in items[:6]],
            "reserved": [
                expand(t, old, new, eol)
                for old, new, eol in (
                    ("parcel", "shifted", "\n"),
                    ("count", "newCount", "\r\n"),
                    ("widget", "w2", "\n"),
                )
                for t in items[6:]
            ],
        }
        for n, items in CASES.items()
    }
