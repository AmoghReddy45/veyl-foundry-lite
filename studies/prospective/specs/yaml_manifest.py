"""Export chunked manifests with carry-forward defaults"""

repo = "yaml"
request = """Implement yaml.safe_dump_manifest(records, stream=None, *, size=2, defaults=None) and SafeDumper.dump_manifest(records, *, size=2, defaults=None) on an instance before open. Output a safe YAML document stream with explicit start markers, no aliases and mapping insertion order preserved. Each document maps 'offset' (zero based global index) then 'items' (list). Batch in size groups. Each input is a mapping. Start with a copy of defaults, overlay non-null entries, remove keys on None. A '_carry' list on that record names keys whose resulting presence/value should persist as defaults for subsequent records, including across documents. Never emit _carry. No input mutation. Empty iterable writes nothing. Reject size <= 0 by ValueError even for empty input. Top level returns text or writes to text stream and returns None. Instance writes to its given stream."""
axes = [
    [
        [{"a": 1}, {"b": 2}],
        [{"a": 3, "_carry": ["a"]}, {"b": 1}, {"b": 2}],
        [{"x": None, "_carry": ["x"]}, {}, {}],
        [],
        [{"x": 1}, {"x": None}, {}],
    ],
    [2, 1, 0, 4],
    [{}, {"x": 1}, {"a": 0, "x": 2}],
    [False, True],
]
mutation = ["for key in row.get('_carry',[]):", "for key in []:"]
anchor = [[{"offset": 0, "items": [{"a": 1}, {"b": 2}]}], True, True, True]


def exercise(case):
    import yaml, copy, io

    rows, size, defaults, write = case
    before = copy.deepcopy([rows, defaults])
    options = {"size": size, "defaults": defaults}
    out = io.StringIO()
    try:
        val = yaml.safe_dump_manifest(iter(rows), out if write else None, **options)
        text = out.getvalue() if write else val
        dest = io.StringIO()
        d = yaml.SafeDumper(dest)
        try:
            d.dump_manifest(iter(rows), **options)
        finally:
            d.dispose()
        docs = list(yaml.safe_load_all(text))
        return [
            docs,
            (not write or val is None)
            and docs == list(yaml.safe_load_all(dest.getvalue())),
            before == [rows, defaults],
            text.count("---") == len(docs)
            and all(list(x) == ["offset", "items"] for x in docs),
        ]
    except ValueError:
        return "invalid"


def install():
    import yaml

    def chunks(records, stream=None, *, size=2, defaults=None):
        if size <= 0:
            raise ValueError
        data = dict(defaults or {})
        docs = []
        for i, row in enumerate(records):
            item = data.copy()
            for k, v in row.items():
                if k == "_carry":
                    continue
                if v is None:
                    item.pop(k, None)
                else:
                    item[k] = v
            for key in row.get("_carry", []):
                if key in item:
                    data[key] = item[key]
                else:
                    data.pop(key, None)
            if i % size == 0:
                docs.append(dict(offset=i, items=[]))
            docs[-1]["items"].append(item)
        return yaml.safe_dump_all(docs, stream, explicit_start=True, sort_keys=False)

    yaml.safe_dump_manifest = chunks
    yaml.SafeDumper.dump_manifest = lambda self, records, **kw: chunks(
        records, self.stream, **kw
    )
