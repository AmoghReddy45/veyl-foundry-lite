"""Layered deployment documents with key retirement"""

repo = "yaml"
request = """Implement yaml.safe_layers(stream, *, append=False) and SafeLoader.read_layers(*, append=False) consuming the remaining YAML documents, returning a merged dict. Ignore null documents. Reject other non-mapping roots with ValueError. Within mappings use normal safe scalar and merge-key semantics. Recurse on nested mappings even when the old value was scalar or missing. A null mapping value removes a key, null list elements stay. For lists, append to a previous list only when append is true, else replace. Updates to one aliased mapping must not change another. Keep the caller's loader open and exhausted. Existing safe_load must remain unchanged."""
axes = [
    [
        "x: 1",
        "x: [a, null]\ny: {z: 3}",
        "x: &cfg {v: 1}\ny: *cfg",
        "x: {a: 2}\ny: [1]",
        "null",
    ],
    ["x: 2", "x: {v: 4, z: null}", "x: [b, null]", "x: null\ny: [2]", "null", "[one]"],
    [False, True],
    ["", "\n---\ny: {extra: 5}"],
]
mutation = ["append and isinstance", "False and isinstance"]
anchor = [{"x": 2}, True, True]


def exercise(case):
    import yaml
    from io import StringIO

    a, b, append, tail = case
    text = a + "\n---\n" + b + tail

    def read(fn):
        try:
            return fn()
        except ValueError:
            return "invalid"

    r = read(lambda: yaml.safe_layers(StringIO(text), append=append))
    loader = yaml.SafeLoader("intro: ok\n---\n" + text)
    loader.get_data()
    other = read(lambda: loader.read_layers(append=append))
    ok = not loader.check_data() if r != "invalid" else True
    loader.dispose()
    return [r, r == other, ok]


def install():
    import yaml, copy

    def layers(self, *, append=False):
        def overlay(a, b):
            out = copy.deepcopy(a) if isinstance(a, dict) else {}
            for k, v in b.items():
                if v is None:
                    out.pop(k, None)
                elif isinstance(v, dict):
                    out[k] = overlay(out.get(k), v)
                elif isinstance(v, list) and append and isinstance(out.get(k), list):
                    out[k] = out[k] + v
                else:
                    out[k] = copy.deepcopy(v)
            return out

        result = {}
        while self.check_data():
            obj = self.get_data()
            if obj is None:
                continue
            if not isinstance(obj, dict):
                raise ValueError
            result = overlay(result, obj)
        return result

    def load(stream, **kw):
        loader = yaml.SafeLoader(stream)
        try:
            return layers(loader, **kw)
        finally:
            loader.dispose()

    yaml.SafeLoader.read_layers = layers
    yaml.safe_layers = load
