"""Manually marked sites. Each row is a standalone source document."""

# Six observable questions then thirteen disjoint audit templates. Marks are
# expanded locally, never sent to an agent. See expand().
BOOK = {
    "parso": [
        "~=0\nprint(~, obj.^)",
        "~=2\ndef f(^): return ^\nprint(~)",
        "# ^\n~='^'\nprint(f'{~}')",
        "~=0\nprint([^ for ^ in ~])",
        "~=1\ndef fn(x=~): return x+~",
        "~ = 4\ndef fn(^=~):\n    return [^ for ^ in ^]\nprint(f'{~}:{obj.^}')",
        "~ = [1,2]\ny = [(^,j) for ^ in ~ for j in ^ if ^]",
        "~ = 1\n@wrap(~)\ndef foo(x: ~ = ~):\n    ^=3\n    return ^",
        "~ = 0\ndef f():\n    global ~\n    ~+=1\n    return ~",
        "~ = 1\nfun = lambda ^=~: (^, lambda: ^)\nlast=~",
        "~ = 1\ndef read():\n    return ^\n    ^ = 3",
        "~ = 0\nprint(obj.^, use(^=~), {'^': ~})",
        "~ = 1\nprint(f'^ {~!r:>{~}} {user.^}')",
        "~ = 2\ndef outer(^):\n    def inner(x=^): return ^\n    return inner",
        "~ = 0\nvalues = [~+j for j in range(~) if ~]",
        "~ = 1\nprint((lambda x: x+~)(~), (lambda ^: ^)(~))",
        "~ = 4\ndef a():\n    def b():\n        return ~\n    return b",
        "~ = 1\n~ += 1\nprint(f'π😺 {~}', obj.^)  # ^",
    ],
    "jinja2": [
        "{{ ~ }} {{ user.^ }}",
        "{% for ^ in ~ %}{{ ^ }}{% endfor %}",
        "{# ^ #}{{- ~ -}}{{ '^' }}",
        "{% set ^ = ~ + 1 %}{{ ^ }}",
        "{% with ^ = ~ %}{{ ^ }}{% endwith %}{{ ~ }}",
        "{% for ^ in ~ if ^.on %}{{ ^ }}{% else %}{{ ~ }}{% endfor %}{{ user.^ }}",
        "{% macro card(^) %}{{ ^ }}{% endmacro %}{{ card(~) }}",
        "{{ fn(^=~) }}{{ ~|^ }}",
        "{% with ^=~, other=~ %}{{ other }} {{ ^ }}{% endwith %}",
        "{% raw %}{{ ^ }}{% endraw %} {{~}}",
        "{% for x in xs %}{% set ^ = ~ %}{{ ^ }}{% endfor %}{{ ~ }}",
        "{% for a,^ in ~ %}{% for z in ^ %}{{ ^ }}{% endfor %}{% endfor %}{{ ~ }}",
        "{{ ~ is ^ }} {{ box['^'] }}",
        "{{ ~ }}{% set ^ = fn(^=~) %}{{ ^ }}",
        "{% macro run(t) %}{{ t.^ }} {{ ~ }}{% endmacro %}{{ run(~) }}",
        "{%- if ~ -%}{{ ~.^ }}{% else %}{{ ~ }}{%- endif -%}",
        "{% with ^=0 %}{% for x in ^ %}{{ ^ }}{% else %}{{ ^ }}{% endfor %}{% endwith %}",
        "{{ {'^': ~} }} {# {{^}} #} 😺 {{~}}",
    ],
    "dotenv": [
        "~=1\nB=$^ # ^",
        "X=${^}\n~=v\nC=${~}",
        "export '~'=one\nB='${~}'",
        "~=a\n^=${~}\nY=${^}",
        "~=0\nX=${~:-^}:${other:-^}",
        "A=${^}\nexport '~'=${^}\nB=\"π\n${~}\"\n^=${~}\nD=${^}",
        "# ^\n~=v\nB=ok # ${^}\nC=${~}",
        "~\nB=${~:-missing}\n^\nD=${^}",
        "export ~ = 'first'\nZ=\"# ${~} ${~}\" # ${^}",
        "K=${^}\n~=one\n^=two\nW=${^}",
        "~=${^:-seed}\nexport '^'=\"${~}/next\"\nC=${^}",
        "~=x\nB=$${~}:${^_suffix}:${~}",
        'Y="header\n^=fake\n${^}"\n~=z\nZ=${~}',
        "  export '~'  =  'a'\nS='one\n${~}\nthree'",
        "~=yes\nZ=prefix#${~} # ${^}",
        "~=yes\nZ='x ${other:-^} ${~:-foo}'",
        "X=${^}\n# ^=x\nK='${^}'",
        '~=\'😺\'\nX="\\" ${~}"\nY=${~}',
    ],
    "sqlparse": [
        "SELECT ~.x, '^.y' FROM a AS ~",
        "select ~.x from a ~ join b z on z.id=~.id",
        'select "~".x from sch.a AS "~"',
        "select (select ~.x from b other) from a ~",
        "select (select ^.x from b ^) from a ~",
        "select ~ /* ^ */ .x,(select ^.x from b AS ^) from s.t as ~ where exists(select 1 from h j where j.id=~.id)",
        "SELECT ~.*,~.^ AS ^ FROM a AS ~",
        "select ~.id from (select ^.id from foo ^) AS ~",
        "select ~.x from a ~ where ~.id in (select z.id from t as z where z.v=~.v)",
        "WITH s AS (select ^.x from t ^) SELECT ~.x FROM s AS ~",
        "select count(~.id),max(~ . v) from t as ~ group by ~.id",
        'select "~" . "^" as "^" from t "~" order by "~"."^"',
        "select ~.id, (select max(^.a) from x join b ^ on x.k=^.k) from a as ~",
        "select ~.v from schema1.^ AS ~ join z b on b.^=~.id",
        "select ~.x from t ~ where exists (select 1 from x ^ where exists (select 1 from z q where q.x=^.x))",
        "select -- ^.v\n ~.x, 'π ^.id' from foo /*alias*/ AS ~",
        "select (select ~.x from t j where j.y=~.y), (select ^.x from t ^) from foo ~",
        "SELECT ~.x FROM foo f LEFT JOIN bar AS ~ ON f.key=~.key WHERE ~.x IS NOT NULL",
    ],
    "jmespath": [
        "~.^",
        "{^: ~, second: ~.name}",
        "items[?^.active].^",
        "~ | ^",
        "map(&^.x, ~)",
        "{^: @.~ || ~, other: items[?^].^, xs: map(&^, ~)}",
        '["~", @."~".^, thing."^"]',
        "foo[?^ == '^'] || ~",
        "@ | @ | ~.name",
        "sort_by(~, &^)[*].^",
        "~[*].{^: ^, x: @.^}",
        "contains(~, '^') && ~.active",
        "items[].^ | [^, @.^]",
        "{a: ~, b: {^: ~}, c: obj.{a: ^}}",
        "length(~[?^ != null]) > `0`",
        "map(&{^: ^, n: ^x}, ~)",
        "~[0] || @.~[-1]",
        '~ || `{"^":"^"}`',
    ],
    "tomlkit": [
        "tool.~ = '^'",
        "[tool]\n~ = { ^ = 1 }",
        '[tool."~".extra]\n^=1',
        "[[tool.~]]\nx=1\n[[tool.~]]\nx=2",
        "tool = { ~ = 1, other = { ^ = 2 } }",
        "# [tool.^]\n['tool' . '~'.sub]\n^='^'\n[other.tool.^]\nz=1",
        "[tool]\n~.a=1\n~.b=2",
        "['tool.^']\n^=0\n[tool.~]\na=1",
        'tool . "~" . ^ = "^" # ^',
        "tool={ '~' = { ^ = 3 }, more = 5 }",
        '["tool" . ~ ] # 😺\n[tool.~.x]\nz=3',
        "[tool.other]\n^=2\n[tool.~]\n^=3",
        'a="""hi\n[tool.^]\n"""\n[tool.~]\nx=0',
        "[[tool.~.a]]\nname='^'\n[[tool.~.a]]\nname='two'",
        "[tool]\n'~' = [1, 2] # .^\n[other]\n^ = 9",
        'tool."^.a"=2\n"tool".~.b=3',
        "[[tool.other]]\n^=1\n[[tool.other]]\n^=2",
        "[tool.~.child]\nx=0\n[tool.~]\ny=2",
    ],
    "yaml": [
        "jobs: {~: ^, x: 2}",
        "jobs:\n - ~: 1\n - ~: 2",
        "jobs:\n  '~': {^: 2}\nother: {^: 1}",
        "---\njobs: {~: 1}\n---\njobs: {~: 2}",
        "jobs:\n  ? ~\n  : x",
        "other: &^ {^: old}\njobs: [[{'~': 1}], {x: *^}] # ^",
        "jobs:\n  - a: 0\n    ~: 2\n    more:\n      ^: no",
        "jobs: {~: [ {^: yes} ], other: '^'}",
        'jobs: [{ "~": 1 }, {"~": 2}]',
        "jobs:\n - - ~: value\n   - x: 0\n - ~: y",
        "base: &b {^: 0}\njobs:\n  <<: *b\n  ~: 2",
        "other:\n  jobs: {^: 3}\n'jobs':\n  ~: 1",
        "jobs:\n  ~: |\n    ^: x\n    jobs: {^: 1}",
        "jobs: &a\n  !!str ~: value\nmore: *a",
        "---\njobs: [{~: z}]\n...\n---\njobs:\n  ~: v\n",
        "jobs: { ? '~' : '^' }",
        "base: &b {^: 2}\njobs: [*b]",
        "# 😺 ^\njobs: [ {~: ^}, [ {~: '^'} ] ]",
    ],
    "tinycss2": [
        ".~ { content: '.^'; }",
        ":is(.~, .x):not(.~){}",
        "@media screen { .~ { --x: .^; } }",
        "div.¤ > .~ {}",
        "@supports selector(.~) { [x='.^'] .~ {} }",
        ".a:has(> .~) { & ./**/~ { background: url(.^.png); --x:.^ } }",
        ".~,.~:hover{--name:.^; color:red}",
        "div:nth-child(2n+1 of .~, .item) {}",
        "@media (min-width: 1px) { @supports (color: red) { .~ {} } }",
        "@supports selector(:is(.~, .x)) { .~::after { content:'.^' } }",
        "/* .^ */ [class|='^'].~ {background:url('x.^')}",
        ".a { &.~ { & > .~ { color: red } } }",
        ".¤.other, ./**/~ {}",
        ".~ { --expr: fn(.^, .^); }",
        "@keyframes ^ {from {--x:.^} to {opacity:1}} .~ {}",
        "div:where(.~):has(+ a:not(.~)) {}",
        "[title='. ^'] {--x: .^;}",
        "/* 😺 */ .^_extra, .~.¤ { margin:0 }",
    ],
    "pygments": [
        "const s='.^'; obj.~;",
        "x?.~ + x['~']",
        "const x = {~: ^, v: obj.~};",
        "const {§} = obj; use(^);",
        "const s = `x.^ ${x.~}`;",
        "const r=/x.^/; const t=`^${fn({§}).~}`; x[/* ^ */'~'];",
        "let ^ = a.~; const x={§, q:^};",
        "const {~: alias, other: ^2} = x;",
        "const a = ['^']; const b = obj [ '~' ];",
        "// x.^\nx /* ^ */ . /* ^ */ ~;",
        "const obj = { '~': 1, [^]: x.~ };",
        "obj?.['~']?.~;",
        "const t = `.^ ${`.${a.~} .^`}`;",
        "const test = /x.^/.test(x.~);",
        "let x; if (ok) { ^; } const y = {§};",
        "function f({§}) { return { ~: ^ }; }",
        "const a = ({§}) => obj.~ + ^;",
        "/* 😺 */ const x = [{~: a.~}, '^'];",
    ],
    "markdown_it": [
        "[x][~] and `[x][^]`\n\n[~]: /go\n",
        "[^]→ then [^][÷]\n\n[~]: /x",
        "![alt][~] and [^](/^)\n\n[~]: /go",
        "> [x][~]\n\n> [~]: /go\n",
        "[x][«]\n\n[~]: /path\n[«]: /second",
        "[`x`][~] [^]→ ![^][÷] \\[^]\n\n[~]: /x",
        "[~]: /x\n\n[^]→ and [**strong**][~]",
        "```text\n[x][^]\n```\n\n[~]: /x\n\n[x][~]",
        "    [x][^]\n\n[~]: /x\n\n[^]→",
        "![^]→ [^][÷] [x][~]\n\n[~]: /img",
        '[x][~] and [^](url "^")\n\n[~]: /^ "^"',
        "[^][~] [x][«]\n\n[«]: /x",
        "<div>\n[x][^]\n</div>\n\n[~]: /x\n\n[x][~]",
        "- [^]→\n- ![x][~]\n\n[~]: /x",
        "`[^]` [x][~]\n\n[~]: /x",
        "\\[^] and [a [b]][~]\n\n[~]: /x",
        "[~]: /one\n[~]: /two\n\n[x][~]",
        "😺 [^][÷] and [x][~]\n\n  [~]: <url>\n",
    ],
}


# Extra end-to-end documents combine features inside a single client buffer.
DOCUMENTS = {
    "sqlparse": """WITH r AS (SELECT ^.x FROM t ^)
SELECT q.x, ~.id, (
  SELECT max(n.val) FROM items n
  WHERE n.i = ~.id AND EXISTS (
    SELECT 1 FROM d AS "^" WHERE "^".i = n.i))
FROM (SELECT ^.x FROM r AS ^) q
JOIN app.source AS "~" ON q.x = ~ /* join */ .id
ORDER BY "~".id""",
    "dotenv": """# build file
export 'old'="^"
export '~' = "${^:-seed}"
STANZA='
^=not_an_assignment
${~} # ${~:-fallback}
'
export OTHER=${~} # ${^}
export ^="${~}:a"
DONE=$^:${^}
""",
    "jinja2": """{# ^ #}
{% macro wrap(v) %}{{ fn(^=~) }}{{ v.^ }}{% endmacro %}
{%- for k,^ in ~ if ^ -%}
  {% with ^=^.name, copy=^ %}{{ ^ }}{{ copy }}{% endwith %}
{%- else -%}
  {{ wrap(~) }}
{% endfor %}
{% set ^ = ~ or fallback %}
{{ ^ }}""",
    "jmespath": """{
  profile: {^: @."~", fallback: account.^ || ~},
  projection: users[?^.active].{value: ^, tags: tags[].^},
  sorted: sort_by(~, &^) | [0].^,
  copy: (@ | ~.name)
}""",
    "parso": """~ = [1,2]
@wrap(~)
def outer(a: ~ = ~):
    def inner(^=~):
        return f'π ^ {^} {obj.^}'
    return [(lambda ^=x: ^)() for x in ~], inner
values = [^ for ^ in ~ if ^]
print(f'{obj.^}:{~!r}')""",
    "pygments": """const show = ({§, cols: [other]}) => {
  const copy = {§, '~': input?.['~'], [^]: '^'};
  if (/x.^/.test(^)) { ^; }
  return `^:${copy /* note */ .~} ${`x.${other.~}`}`;
};""",
    "yaml": """---
jobs: &all
  - &one { ~: 1, labels: {^: 2} }
  - { <<: *one, '~': value }
  - *one
archive: *all
---
"jobs": [[{ !!str "~": '^' }]]
""",
    "tinycss2": """@supports selector(.¤:has(> .~)) {
  @media screen {
    [x=".^"]:is(.~, .x) {
      --data: fn(.^);
      & > ./**/~:nth-child(2 of .¤) { content: '.^' }
    }
  }
}""",
    "tomlkit": """note = '''
[tool.^]
'''
[tool]
'~'.x = { ^ = 1, help = "tool.^" }
[[ tool . "~" . flags ]]
^ = 2
[[tool.~.flags]]
^ = 3 # tool.^""",
    "markdown_it": """# [^]→

> See ![x][«] and `[x][^]`

- [^][÷]
- [a [b]][~]

```md
[^]: /fake
```

[~]: /here
  "see ^"
[~]: /other
""",
}
for name, document in DOCUMENTS.items():
    BOOK[name].append(document)


def expand(template, old, new, ending):
    marks = {
        "~": (old, new),
        "^": (old, None),
        "§": (old, new + ": " + old),
        "÷": ("", new),
        "→": ("", "[" + new + "]"),
        "«": (old.upper(), new),
        "¤": ("\\" + format(ord(old[0]), "x") + " " + old[1:], new),
    }
    source = answer = ""
    edits = []
    for char in template.replace("\n", ending):
        left, right = marks.get(char, (char, None))
        if right is not None:
            edits.append([len(source), len(source) + len(left), right])
        source += left
        answer += right if right is not None else left
    # Check the independent application path including empty insertions.
    replay = source
    for i, j, value in reversed(edits):
        replay = replay[:i] + value + replay[j:]
    if replay != answer or new in source:
        raise ValueError(template)
    return {"args": [source, old, new], "answer": [edits, answer]}


def panel():
    out = {}
    for n, templates in BOOK.items():
        a = [expand(t, "badge", "signalKey", "\n") for t in templates]
        b = [expand(t, "meter", "kind_id", "\r\n") for t in templates[6:]]
        out[n] = {"probe": a[:6], "reserved": a[6:] + b}
    return out
