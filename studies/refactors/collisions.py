"""Independent stress inputs using aliases, exact spelling collisions and deeper syntax."""

from corpus import expand

# First six templates for tests. Others for the reserved panel.
MORE = {
    "sqlparse": (
        "date",
        "owner",
        [
            "select ~ . id from a ~",
            "select (~.id + ~.v) as ^ from a AS ~",
            "select ~.id from t as ~ join x on ~.id=x.id and x.i=~.i",
            'select x.id from t as "~" join x on x.id=~.id',
            "select ~.id from t ~ where exists (select ^.x from x /*inner*/ ^)",
            "select ~ /* . */ .id, (select ^.x from x ^ where ^.v>1) from t AS /* outer */ ~",
            "select ~.i as ^ from (select ^.i from t ^) /* src */ ~",
            "select (select max(x.v) from x where x.id=~.id) from foo AS ~",
            'select "~".id from a as ~ order by "~" /* y */ . id',
            "select ~.i from foo ~ join t as b on ~.id=b.id where exists(select 1 from x as ^ where ^.id=b.id)",
            "with q as (select ^.id from a ^),r as (select ^.id from q ^) select ~.id from r ~",
            "select ~.id, count(*) over(partition by ~.i order by ~.x) from foo ~",
            "select ~.* from a /* a */ AS -- x\n ~ where ~.k>0",
            "select ~.k from (select x.k from x) as /*c*/ ~ where (~.k+1)>0",
            "select ~.k, (select (^.id) from t as ^ where ^.id=x.id) from a ~ join x on x.id=~.id",
        ],
    ),
    "jinja2": (
        "items",
        "defined",
        [
            "{{ ~ is not ^ }}",
            "{{ ~|^ }} {{ x.^ }} {{ ~ }}",
            "{% for ^ in ~ if ^ %}{{ other }}{% else %}{{ ~ }}{% endfor %}",
            "  {%- set ^ = ~|default(~) -%}{{ ^ }}",
            "{% with a=~,^=~ %}{% set x=^ %}{{ ^ }}{% endwith %}",
            "{% raw -%}\n{{ ^ }}\n{%- endraw %} {{- fn(^=~) if ~ is not ^ else ~ -}}",
            "{{ ~ is not ^ and ~|^ }}",
            "{{ ~ if user.^ is not ^ else fn(^=~) }}",
            "{% for row in ~ -%}{% set ^ = ~ %}{{ ^ }}{% else %}{{ ~ }}{% endfor %}",
            "{% with a=~, ^=fn(^=~) %}{{ ^ }}{% endwith %}{{ ~ }}",
            "{% macro thing(a,^) %}{{ ^ }}{% endmacro %}{{ thing(a=1,^=~) }}",
            "{{ '}}' }}{{ ~ }}{# {{^}} #}",
            "{% raw %}{{ ^ }}{{ 'endraw' }}{% endraw -%}\n   {{ ~ }}",
            "{{ [~][0] }}{% for ^, x in ~ if ^.^ %}{{ ^ }}{% endfor %}{{ ~ }}",
            "{{ ~ }}\n     {%- set ^ = {'^': ~} -%}\n {{ ^ }}",
        ],
    ),
    "parso": (
        "target",
        "key",
        [
            "~=1\nprint(f'^ {~!r}')",
            "~=1\ndef f():\n    global ~\n    return ~",
            "~=[]\nx=([^ for ^ in ~])",
            "~=1\ndef f(^: ~ = ~): return ^",
            "~=0\nx=[~ for x in [^ for ^ in items] if ~]",
            "~=1\nprint(f'π {~:{~}}', (lambda ^: ^)(~))\nfor ~ in rows: print(~)",
            "~= 1\nfor ~, x in xs:\n    y=~",
            "~= 1\nprint(f'{~!r}', f'{~!r:{~}}')",
            "~ = xs\ny = [^ for a in ~ for ^ in a if ^]",
            "~=1\nfor a,~ in pairs:\n    print(f'{~:.2f}')",
            "~=0\ndef f():\n    global x, ~\n    return f'{~!s}'",
            "~=1\nf=lambda *, ^=~: ^\nprint(f(^=~))",
            "~=1\nprint([(~,x) for x in (lambda ^: ^)(~)])",
            "~=1\nprint( (lambda ^: f'{^}')(~), {~: ~} )",
            "~ = xs\ndef f():\n    for ^ in xs: pass\n    return ^",
        ],
    ),
    "tomlkit": (
        "tool",
        "options",
        [
            "tool.~.a = 1",
            "tool={ ~.x = 1, ~.y=2 }",
            "['tool'.'~'.^]\nx=1",
            "tool = { ~ = [ { ^ = 1 } ] }",
            "[ tool . '~' ]\n^ = '''[tool.^]'''",
            "['tool']\n'~'.x = \"a # ^\"\n[tool.~.flags]\n^=1",
            "tool.~.^.^=1",
            "tool={ '~'.one = 1, ~.two=2, z={^=0} }",
            "[tool]\n'~'.^ = [ { ^ = 42 } ]",
            "desc='''a # z\n[tool.^]\n'''\n[tool.~.extras]\n^=1",
            "tool.'~'.flags = { a = {^ = true}, ^ = 1 }",
            "[tool.~]\nopt='abc'\n[tool.~.^]\na=1",
            "[tool.~.branches.a]\n^=1\n[tool.~.branches.b]\n^=1",
            '# x\n[tool.~]\nflags = ["#","tool.^"]',
            "other = {tool = { ^=true }}\n['tool'.~]\n^=0",
        ],
    ),
    "yaml": (
        "node",
        "result",
        [
            "jobs:\n  &^ ~: y",
            "jobs:\n  &^ '~': 1",
            "jobs: [ { !!str '~': x } ]",
            "jobs:\n  ? &k ~\n  : *k",
            "jobs: &^ [ { '~': 1 }, { ^x: 0 } ]",
            "jobs: [{ &^ !!str '~': 1, x: *^ }, [ {~: y} ]]",
            'jobs:\n  &^ "~": v\n  b: *^',
            "jobs: [{ &^ ~: 0 }, { x: *^ }]",
            "jobs:\n - ? &a !!str '~'\n   : v",
            "jobs:\n  # ^\n  !!str &^ ~: z",
            "jobs: [{ &^ '~': x, other: *^ }]",
            "jobs:\n  ~: &^ v\n  x: *^",
            "jobs: [ {~: v}, { !!str ~: b } ]",
            "jobs: { x: {^x: '^'}, '~': 1 }",
            "jobs:\n  &^ # ^\n  ~: z",
        ],
    ),
    "dotenv": (
        "export",
        "value",
        [
            "export ~=x\nX=${~}",
            "'~'=0\nA=\"${~}\\n${~}\"",
            "~=${^:-1}\nB=abc#${~}",
            "~\nI=${~}\n^\nO=${^}",
            "~='x'\nX=\\${~}\nB=${~:-^}",
            "export '~'=x\nVAR='x\nexport ^=y\n${~}'\n^=${~}\nAFTER=${^}",
            "export '~'=${^}\nexport b=${~}",
            '~=a\nA="a\\n${~}\\t${~}"',
            "~\nA=${~}#${~} # ${^}",
            'export ~ = test\nB="${~}\\"${~}"',
            "X='line\n^=no'\n~=\nB=${~:-zzz}",
            "~=val\nB=\\${~}:${~}:${^_next}",
            "~=a\nX=ok # ${^}\nexport '^'=${~:-^}",
            "export ~='qq'\nK='${~} ${~:-x}'",
            '~=hello\nB="\\\\${~}\\n${~}"',
        ],
    ),
    "tinycss2": (
        "card",
        "slot",
        [
            ".¡ { color:red }",
            "@SUPPORTS selector(.~) { .~ {} }",
            ".a{&:has(.~){--x:.^}}",
            ".~ { &/**/.~ {margin:0} }",
            "div:NTH-CHILD(odd of :is(.~, .x)){}",
            "@media screen{ .¡:is(.~, .x){--a: .^; & .~ {content:'.^'}} }",
            "@supports (display:grid) and selector(.~) { .~ {} }",
            ".a{ --x:fn(.^); &.¡{ color: red; }}",
            ".a { & :not( .~ ):nth-child(even of .~) { margin:0 } }",
            ".¡.¤ { --class: .^ }",
            ".~ { --local: { .^: .^ }; color:red }",
            ".a { &.~/****/ { --x: 1 } &.¡ { --x:2 } }",
            ".item:HAS(.~):where(:not(.~)) {}",
            "@MEDIA all { ./**/¡ { --x: url(.^.png) } }",
            ".¤:not([x='.^^']) { --a: .^ }",
        ],
    ),
    "pygments": (
        "value",
        "label",
        [
            "var ^ = ok ? ^ : a.~;",
            "if (x) /foo.^/.test(x.~);",
            "x = [ '^' ]; if (a) { ^; } else { use(x.~) }",
            "const {§, a: [b]} = obj; f(^);",
            "const t=`foo ^ ${({§}).~}`;",
            "if (ok) /x.^/.test(x.~); const obj={q: ok ? ^ : y, §};",
            "const o={x: flag ? ^ : false, §};",
            "const x=ok ? ^ : user.~;",
            "if (ok) /x.^/.test(o.~); else f({§});",
            "let obj = { [fn('^')]: obj.~ };",
            "const a={...x, §, [fn('^')]: 2};",
            "let ^; ({§} = obj); const b = x?.[ '~' ];",
            "x = foo / a.~ / 2; y = /[.]/.test(obj.~);",
            "const tpl = `^. ${({ ^x: {§} }).^x.~}`;",
            "const {nested: {§}} = x; obj[/* block */ '~'];",
        ],
    ),
    "markdown_it": (
        "page",
        "note",
        [
            "[a ![^]→][~]\n\n[~]: /path",
            "[x][~] `[x][^]`\n\n[~]: /go",
            "[^]→\n\n- [~]: /ok",
            "![link][~]\n\n[~]:\n  /go",
            '[x][~]\n\n[~]: /a\n  "[x][^]"',
            "[a ![x][~]](/ok) `[x][^]`\n\n> [~]: /url",
            "[a ![^]→][~] and [^][÷]\n\n[~]: /url",
            "[![alt][~]](dest) [more][~]\n\n[~]: /ref",
            "> - [~]: /url\n\n[x][~]",
            '[~]:\n  <x>\n  "[x][^]"\n\n[^]→',
            "[^]→ and [x][~]\n\n- [~]: /ur",
            "![a ![^]→][~]\n\n[~]: /url",
            "[x](<[^]>) [^]→\n\n[~]: /path",
            "\t[foo][^]\n\n[foo][~]\n\n[~]: /x",
            "\\\\[^]→ [x][~]\n\n[~]: /url",
        ],
    ),
    "jmespath": (
        "length",
        "contains",
        [
            "length(~)",
            "sort_by(@.~, &^)[0].^",
            "map(&^.x, ~) | [0]",
            "@ | @ | ~ || ^x",
            "{^: length(~), a: [~, user.^]}",
            "contains(~, '^') && (map(&^, @.~) | [0].^)",
            "length(~) > `0` && contains(~, '^')",
            "@ | {^: @.~, a: length(~)}",
            "map(&[ ^, @.^ ], ~) | [0][0]",
            "@.~[?contains(^,'^')].^",
            "(@ | @).~",
            "~.foo || (x | ^)",
            "sort_by(~, &length(^)) | [0].^",
            "length(users[?^ == '^']) || ~",
            "map(&{^: ^}, ~) | [0].^",
        ],
    ),
}


def make(template, old, new, ending):
    if "¡" not in template:
        return expand(template, old, new, ending)
    # A six-digit escape has no whitespace separator.
    raw = "\\" + format(ord(old[0]), "06x") + old[1:]
    case = expand(template.replace("¡", "¤"), old, new, ending)
    source, edits = case["args"][0], case["answer"][0]
    for i, edit in enumerate(edits):
        left, right, _ = edit
        if source[left:right].startswith("\\"):
            diff = len(raw) - (right - left)
            source = source[:left] + raw + source[right:]
            edit[1] += diff
            for other in edits[i + 1 :]:
                other[0] += diff
                other[1] += diff
    case["args"][0] = source
    return case


def inputs():
    suite = {}
    for n, (a, b, patterns) in MORE.items():
        suite[n] = {
            "probe": [make(s, a, "nextKey", "\r\n") for s in patterns[:6]],
            "reserved": [
                make(s, old, new, nl)
                for old, new, nl in [
                    (a, "nextKey", "\n"),
                    (b, "z9", "\r\n"),
                    ("badge", "b2", "\r\n"),
                ]
                for s in patterns[6:]
            ],
        }
    return suite
