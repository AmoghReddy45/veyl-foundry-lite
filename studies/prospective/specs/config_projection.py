"""Resolve environment profiles with ordered inheritance"""

repo = "tomlkit"
request = """Support tomlkit.resolve_profile(doc, name, *, strict=True) and TOMLDocument.resolve_profile(name, *, strict=True) under the top-level profiles table. Return a fresh plain dict without control keys. Each named profile may have extends (ordered array of parent names) and unset (array of keys). Resolve each parent recursively and update left to right, then remove unset keys, then update explicit fields. No global visited set: diamonds follow normal right-hand override. Detect cycles and raise ValueError with 'cycle' as sole arg. Missing profile raises KeyError with its name if strict else contributes {}. Never mutate the document or share nested values."""
axes = [
    [["base"], ["left", "right"], ["right", "left"], ["bad"], ["loop"], []],
    [[], ["x"], ["tag", "y"]],
    [True, False],
    [False, True],
]
mutation = ["for key in p.get('unset',[]):", "for key in []:"]
anchor = [{"x": 1, "tag": ["a"]}, True, True]


def exercise(case):
    import tomlkit as t

    parents, unset, strict, override = case
    tree = {
        "profiles": {
            "base": {"x": 1, "tag": ["a"]},
            "left": {"extends": ["base"], "x": 2},
            "right": {"extends": ["base"], "y": 3},
            "loop": {"extends": ["final"]},
            "final": {"extends": parents, "unset": unset},
        }
    }
    if override:
        tree["profiles"]["final"]["x"] = 5
    doc = t.parse(t.dumps(tree))
    before = t.dumps(doc)
    try:
        r = doc.resolve_profile("final", strict=strict)
        other = t.resolve_profile(doc, "final", strict=strict)
        if "tag" in other:
            other["tag"].append("z")
        return [r, type(r) is dict, t.dumps(doc) == before]
    except (ValueError, KeyError) as e:
        return [type(e).__name__, e.args[0], t.dumps(doc) == before]


def install():
    import tomlkit as t
    from tomlkit.toml_document import TOMLDocument

    def resolve(doc, name, *, strict=True):
        profiles = doc.unwrap().get("profiles", {})

        def get(key, trail):
            if key in trail:
                raise ValueError("cycle")
            if key not in profiles and strict:
                raise KeyError(key)
            p = profiles.get(key, {})
            ans = {}
            for par in p.get("extends", []):
                ans.update(get(par, trail + [key]))
            for key in p.get("unset", []):
                ans.pop(key, None)
            ans.update({k: v for k, v in p.items() if k not in ("extends", "unset")})
            return ans

        return get(name, [])

    t.resolve_profile = TOMLDocument.resolve_profile = resolve
