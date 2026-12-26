"""Public instructions and one example per package. No scored examples here."""

SCOPE = {
    "parso": (
        "python.tree",
        "item = 1\nprint(item)\n",
        """Implement a Python module binding rename for valid Python 3.11 sources. Rename bindings and uses of the module variable old, including module assignments, global declarations and reads from nested scopes that resolve to it. A function or lambda binding (parameter or local assignment anywhere in the body) shadows it throughout that body. Defaults, annotations and decorators are evaluated outside the function. Respect nested functions and comprehension scopes including the outermost iterable. Include code in f-string expressions. Exclude attribute names, keyword argument labels, comments and string text. No classes, imports, nonlocal, assignment expressions or pattern matching. The first statement after any comments assigns old. Only plain identifiers are involved.""",
    ),
    "jinja2": (
        "parser",
        "{{ item }}",
        """Migrate a free input variable of a Jinja template, using the standard Environment. Rename reads of the external old variable only. Respect for loops (iterable outside, targets bind in body and filter, else outside), macro parameters, with targets (all RHS evaluated outside), and simple set statements (RHS then binding until end of current scope). Track nested scopes. Macros in these inputs are top-level and named differently. Include expressions in statements and outputs, including whitespace control. Exclude local targets, attribute names, tests, filter names, keyword labels, comments, raw bodies, strings and template text. Inputs use standard delimiters, no inheritance/imports, conditional bindings or custom extensions.""",
    ),
    "dotenv": (
        "parser",
        "item=x\nB=${item}\n",
        """Rename only the FIRST definition of old in an ordered dotenv file, including references to that version. Rename the key inside any single quotes. Each binding's value reads earlier bindings, then the key is defined, so another definition of old can still read that first version on its RHS. After it shadows the first, stop changing references. A bare key counts as a definition. Follow this project's parse_stream and variable interpolation semantics, including export, spaces, multiline values, single and double quoted values, comments, literal dollars and ${name:-default}. Match only the name of a braced expansion (ignore its literal default). Do not change key lookalikes, bare $name or comments. Inputs parse without errors and use literal placeholder delimiters, no nested expansions.""",
    ),
    "sqlparse": (
        "sql",
        "select item.id from t as item",
        """Rename a relation alias declared in the outermost SELECT of a single query, plus exactly the column and star qualifiers resolving to it. Include correlated subqueries, regardless of textual order. A FROM or JOIN alias of the same spelling in an inner SELECT shadows the outer alias throughout that block, including its own children. A CTE body before the main SELECT is outside its scope. Support AS and implicit aliases, qualified table names, derived tables, scalar and EXISTS subqueries, function calls, joins, whitespace and comments around dots, double quoted identifiers (replace interior only). All matching spellings use the same case. Do not rename column or output alias names, table names, comments, strings or unrelated aliases. The main SELECT has one binding for old. No set operations, ambiguous bindings or lateral joins.""",
    ),
    "jmespath": (
        "parser",
        "item.name",
        """Rename the field old only when it is read directly from the original input object of a JMESPath expression. Treat the input as an object. Each side of ||, &&, comparisons, function arguments and each member of a multiselect list/hash uses its enclosing current object. @ preserves that object. Following a field, index, wildcard, filter or projection the current object changes. A pipe passes the LHS result to the RHS, including an unchanged @. Expression references in map/sort_by use array elements. Never rename object constructor keys, function names, quoted literal data or substrings. Include quoted field identifiers, replacing just the interior. Inputs use JMESPath 1.0 syntax with no identifier escapes, no other expression-reference functions or functions returning the root. Decide structurally, independent of runtime coincidences.""",
    ),
    "tomlkit": (
        "parser",
        "[tool.item]\nx=1\n",
        """Migrate the literal key path tool.old in valid TOML. Rename the second segment everywhere it is spelled as part of that absolute path, including normal and array-of-table headers, dotted assignments, relative keys inside [tool], and inline tables. A quoted segment containing a dot is one key. Preserve every quote, space and comment. Replace only the interior of a quoted matching segment. Other paths, deeper keys, string contents, fake headers inside multiline strings and comments stay unchanged. Use ordinary TOML 1.0, unescaped key spellings and a non-array tool table.""",
    ),
    "yaml": (
        "parser",
        "jobs:\n  item: x\n",
        """Rename mapping keys named old directly under the top-level jobs key in every YAML document. jobs can hold a mapping or sequences nested to any depth ending in mappings. Within such a mapping only change immediate keys. Follow syntax, never materialize aliases or follow merges. Only edit physical definitions at that path. Include block and flow styles, single and double quoted keys (interior only), explicit simple keys, tags and anchors. Skip scalar values, block scalar contents, comments, anchors, aliases, other paths and descendants of each job mapping. Each document has a mapping root with string keys. No escaped keys or complex keys.""",
    ),
    "tinycss2": (
        "parser",
        ".item { color:red }",
        """Rename a CSS class in a stylesheet. Rename a matching ident after a class dot in selector positions, including selector lists, selector functions (:is, :not, :where, :has), the selector part after 'of' in :nth-child, nested style rules with &, @media/@supports rule bodies and @supports selector(...) conditions. Comments can separate dot and name but whitespace cannot. CSS escapes in the class identifier denote their decoded value. Replace the entire raw identifier including any consumed hex escape terminator with the new plain name. Skip strings, attribute selector interiors, declarations (including custom property values), URLs, keyframe contents and comments. No CSS nesting without &, no escaped at-keywords.""",
    ),
    "pygments": (
        "lexers.javascript",
        "x.item",
        """Add a JavaScript property migration to the lexer package. Edit static member access (. and ?.), literal bracket access using single/double quotes, and ordinary object literal or object destructuring property keys including quoted ones. A shorthand property or binding {old} becomes {new: old}, replacing just the identifier. Include code in nested template interpolations. Skip plain variables, unquoted computed keys, array literal strings, numbers, raw template text, strings outside property positions, regex literal contents and comments. Handle whitespace and comments between tokens. For quoted properties edit only the interior. Valid JS subset with unescaped identifiers, no methods, class declarations, imports, JSX or default bindings.""",
    ),
    "markdown_it": (
        "main",
        "[link][item]\n\n[item]: /x\n",
        """Rename an existing CommonMark reference definition label old and its uses. Rename each matching definition (including duplicates) and the label in full link/image references. Match labels case-insensitively. Preserve displayed text. For a collapsed reference [old][] insert new inside the empty brackets. For a shortcut [old] insert the complete [new] immediately after it. These are zero-width edits. Change only real references recognized by MarkdownIt('commonmark'), including in containers. Preserve links' visible text, destinations, titles, escaped brackets, code spans, indented and fenced code, HTML blocks and inline links. Definitions may occur later. Target labels are single words without escapes or interior whitespace.""",
    ),
}

SHARED = """Build a lossless editor refactoring in this repository. Add {pkg}.{module}.plan_rename(source, old, new) and a package-level {pkg}.rename_symbol(source, old, new) that applies that plan. Integrate with the existing language implementation. Preserve all existing APIs.

{scope}

The planner returns an ordered list of nonoverlapping [start, end, replacement] edits on the ORIGINAL str (zero-based Python Unicode character offsets, end exclusive, one minimal token edit per site, no adjacent context). The package API returns only the edited string. Preserve all other characters exactly, including CRLF, Unicode and missing final newlines. Names are distinct nonempty ASCII identifiers and new is unused. Match old case-sensitively unless specified. Return an empty plan and the original text if there are no sites. Calls are independent."""


def imports(n, pin):
    pkg = pin["package"]
    return f"from {pkg}.{SCOPE[n][0]} import plan_rename\nfrom {pkg} import rename_symbol\n"


def jobs(pins):
    tasks = {}
    for n, pin in pins.items():
        module, source, scope = SCOPE[n]
        starts = [i for i in range(len(source)) if source.startswith("item", i)]
        tasks[n] = {
            **pin,
            "request": SHARED.format(pkg=pin["package"], module=module, scope=scope),
            "public": imports(n, pin)
            + f"s={source!r}\nresult=[plan_rename(s,'item','entry'),rename_symbol(s,'item','entry')]",
            "expected": [
                [[i, i + 4, "entry"] for i in starts],
                source.replace("item", "entry"),
            ],
        }
    return tasks
