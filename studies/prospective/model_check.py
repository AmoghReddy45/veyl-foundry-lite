"""Second, finite-domain calculation of the expected outputs.

Only parse literal input axes. Never execute task code, load any project or
look at agent results. These are small models for these fixtures, not drop-in
implementations. They assume successful API wiring and non-mutation flags.
"""

import ast
import io
import itertools as it
import json
import re
import tokenize
import tomllib
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, urlencode


def balance_query(values, floor, reverse, _field):
    def solve(bound):
        total = 0
        out = []
        for item in values:
            if item == "reset":
                total = 0
            if type(item) in (float, int):
                total += item
            if bound is not None:
                total = max(total, bound)
            out.append(None if item == "oops" else total)
        return out[::-1] if reverse else out

    return [solve(floor), True, solve(None)]


def bucket_query(values, gap, _field, project):
    if gap < 0:
        return "invalid"
    classes = {}
    for i, v in enumerate(values):
        classes.setdefault((isinstance(v, bool), v), []).append(i)
    groups = []
    for positions in classes.values():
        for i, x in enumerate(positions):
            if not i or x - positions[i - 1] > gap + 1:
                groups.append([])
            groups[-1].append(x)
    groups.sort()
    return [
        groups if project else [{"key": values[g[0]], "indices": g} for g in groups],
        True,
    ]


def statements(text):
    # Finite SQL grammar in these inputs. A trailing line comment stays
    # with its statement. A bare newline belongs to the next statement.
    start = 0
    for token in re.finditer(r"'[^']*'|;(?: -- [^\n]*\n)?", text):
        if token[0][0] == ";":
            yield text[start : token.end()]
            start = token.end()
    if text[start:]:
        yield text[start:]


def bind_rotations(text, start, shared, tail):
    if start < 1:
        return "invalid"
    rows = []
    registry = []
    for s in statements(text + tail):
        if not shared:
            registry = []
        names = []

        def visit(match, names=names, registry=registry):
            name = match[1]
            if not name:
                return match[0]
            if name not in names:
                names.append(name)
            if name not in registry:
                registry.append(name)
            return "$" + str(start + registry.index(name))

        rows.append([re.sub(r"'[^']*'|-- [^\n]*|(?<!:):(\w+)", visit, s), names])
    return [rows, rows[0], True]


def config_projection(parents, unset, strict, override):
    precomputed = {
        "base": {"x": 1, "tag": ["a"]},
        "left": {"x": 2, "tag": ["a"]},
        "right": {"x": 1, "y": 3, "tag": ["a"]},
    }
    if "loop" in parents:
        return ["ValueError", "cycle", True]
    if "bad" in parents and strict:
        return ["KeyError", "bad", True]
    out = {
        k: v
        for p in parents
        for k, v in precomputed.get(p, {}).items()
        if k not in unset
    }
    if override:
        out["x"] = 5
    return [out, True, True]


def config_promotion(left, right, policy, nested):
    src, dst = map(tomllib.loads, (left, right))
    keys = {k for k, v in src.items() if not isinstance(v, list)}
    collisions = keys.intersection(dst)
    if policy == "other" or (collisions and policy == "fail"):
        return ["invalid", True]
    moved = keys - collisions if policy == "keep" else keys
    dst.update({k: src.pop(k) for k in moved})
    if nested:
        src["meta"] = {"x": 0}
    return [
        {"src": src, "dst": dst},
        [
            True,
            "# first" in left,
            "# carry" in left,
            "# old" in right and not (collisions and policy == "replace"),
        ],
        True,
        True,
    ]


def dispatch_query(q, changes, protect, defaults):
    old = parse_qsl(q, keep_blank_values=True) + list(defaults.items())
    new = {}
    for key, value in changes:
        if key not in protect:
            new.setdefault(key, []).append(value)
    # Preserve the position of every unchanged occurrence. Place a
    # replacement group at its earliest slot, with a fresh slot for new keys.
    slots = [[(k, v)] if k not in new else [] for k, v in old]
    positions = [k for k, v in old]
    for k, edits in new.items():
        if k not in positions:
            slots.append([])
            positions.append(k)
        start = max((i + 1 for i, v in enumerate(edits) if v is None), default=0)
        slots[positions.index(k)] = [(k, v) for v in edits[start:]]
    parts = list(it.chain.from_iterable(slots))
    url = "https://hub.test/a" + ("?" + urlencode(parts) if parts else "") + "#s"
    return [url, url, True, True]


def form_overlay(base, form, marker, take):
    out = []
    for k in dict.fromkeys(k for k, v in base + form):
        values = [v for name, v in base if name == k]
        for name, v in form:
            if name == k:
                values = (
                    [] if v == marker else values + [marker if v == marker * 2 else v]
                )
        last = list(dict.fromkeys(reversed(values)))[:take]
        out.extend([k, v] for v in reversed(last))
    return [out if take >= 0 else "invalid", True, True]


def heading_registry(src, depth, blocked, enabled):
    heads = (
        [(1, "a")]
        if src.startswith("~~~")
        else [
            (len(m[1]), re.sub("[^a-z0-9]+", "-", m[2].lower()).strip("-") or "section")
            for m in re.finditer("^(#+) (.*)", src, re.MULTILINE)
        ]
    )
    ids = []
    for level, name in heads:
        options = [name] + [f"{name}-{n}" for n in range(2, 10)]
        ids.append(
            next(k for k in options if k not in blocked + ids)
            if enabled and level <= depth
            else None
        )
    return [ids, [v for v in ids if v] if enabled else None, True, True]


def inventory_reconcile(changes, initial, debt, _cache, _name):
    ids = list(dict.fromkeys(["x"] + [k for k, v in changes]))
    totals = {
        k: list(
            it.accumulate(
                [v for x, v in changes if x == k], initial=initial if k == "x" else 0
            )
        )
        for k in ids
    }
    if not debt and min(map(min, totals.values())) < 0:
        return ["rejected", [[1, "x", initial, 9]], [], True]
    order = list(dict.fromkeys(ids.index(k) + 1 for k, v in changes))
    docs = [
        [i, k, totals[k][-1], 9 if k == "x" else None] for i, k in enumerate(ids, 1)
    ]
    return [order, docs, [i for i, k, q, t in docs if q > initial], True]


def line_palette(src, words, limit, fold):
    matches = []
    counts = Counter()
    for t in tokenize.generate_tokens(io.StringIO(src).readline):
        if t.type == tokenize.NAME and (
            t.string in words or (fold and t.string.lower() in words)
        ):
            if counts[t.start[0]] < limit:
                matches.append(t.string)
            counts[t.start[0]] += 1
    return [[matches, matches], True, True]


def link_ledger(text, images, start, enabled, _inline):
    rows = []
    seen = []
    for image, target in re.findall(r"(!?)\[\w\]\(([^)]*)\)", text):
        key = target.partition("#")[0]
        num = None
        if enabled and (not image or images) and key:
            if key not in seen:
                seen.append(key)
            num = str(start + seen.index(key))
        rows.append([target, num])
    return [rows, seen if enabled else None, [v for k, v in rows if v is not None]]


def queue_claim(docs, count, now, ttl):
    table = {i: d.copy() for i, d in enumerate(docs, 1)}

    def claim(who, t, duration):
        if count < 0 or duration <= 0:
            return "invalid"
        order = sorted(
            (-d.get("priority", 0), d.get("ready", 0), i, d.get("lane", ""))
            for i, d in table.items()
            if not d.get("done")
            and max(d.get("ready", 0), d.get("lease_until", 0)) <= t
        )
        lanes = [r[-1] for r in order]
        ranks = sorted(
            (lanes[:j].count(lane), lanes.index(lane), i)
            for j, (_, _, i, lane) in enumerate(order)
        )
        ids = [i for _, _, i in ranks[:count]]
        for i in ids:
            table[i].update(owner=who, lease_until=t + duration)
        return ids

    first = claim("a", now, ttl)
    second = claim("b", now + 1, 3) if first != "invalid" else "invalid"
    return [
        first,
        second,
        [[i, d.get("owner"), d.get("lease_until")] for i, d in table.items()],
        [i for i, d in table.items() if d.get("owner") == "a"],
    ]


def regional_routes(edges, depots, radius, closed, directed):
    # All-pairs shortest paths in four vertices.
    nodes = "abxz"
    inf = float("inf")
    dist = {
        (u, v): 0 if u == v and u not in closed else inf for u in nodes for v in nodes
    }
    for u, v, w in edges:
        if not set(closed).intersection((u, v)):
            dist[u, v] = min(w, dist[u, v])
            if not directed:
                dist[v, u] = dist[u, v]
    for k, u, v in it.product(nodes, repeat=3):
        dist[u, v] = min(dist[u, v], dist[u, k] + dist[k, v])
    out = []
    for v in nodes:
        d = {u: dist[u, v] for u in depots if u in nodes}
        best = min(d.values(), default=inf)
        out.append(
            [v, None, []]
            if best == inf or (radius is not None and best > radius)
            else [v, best, [u for u in d if d[u] == best]]
        )
    return out


def release_train(base, events, channel):
    stack = [base]
    out = []
    for action in events:
        raw, _, prerelease = stack[-1].partition("+")[0].partition("-")
        nums = list(map(int, raw.split(".")))
        if action == "stage":
            if not prerelease:
                nums[2] += 1
            suffix = re.fullmatch(re.escape(channel) + r"\.(\d+)", prerelease)
            i = int(suffix[1]) + 1 if suffix else 1
            stack.append(".".join(map(str, nums)) + f"-{channel}.{i}")
        elif action == "ship":
            stack.append(raw)
        elif action == "undo":
            stack = stack[:-1] or [base]
        elif action in ("major", "minor", "patch"):
            k = ["major", "minor", "patch"].index(action)
            stack.append(".".join(map(str, nums[:k] + [nums[k] + 1] + [0] * (2 - k))))
        else:
            return ["invalid", action]
        out.append(stack[-1])
    return [out, True, True]


def retry_ledger(codes, header, budget, limit):
    if min(limit, budget) < 0:
        return ["invalid", True, True]
    waits = []
    stop = None
    for i, code in enumerate(codes):
        if 300 <= code < 400:
            continue
        if code not in (429, 502, 503, 504):
            stop = code
            break
        reset = max([j for j, c in enumerate(codes[:i]) if 300 <= c < 400], default=-1)
        after = (header or "").strip() if i % 2 == 0 else ""
        delay = min(
            limit, int(after) if re.fullmatch("[0-9]+", after) else 2 ** (i - reset - 1)
        )
        if sum(waits) + delay > budget:
            stop = "budget"
            break
        waits.append(delay)
    return [{"waits": waits, "spent": sum(waits), "stop": stop}, True, True]


def sliding_receipts(events, horizon, _lists, _upper):
    if horizon < 0:
        return "invalid"
    out = []
    for i, v in enumerate(events):
        if v is None or v.startswith("-"):
            continue
        prior = next(
            (
                x
                for x in reversed(events[max(0, i - horizon) : i])
                if x in (v, "-" + v, None)
            ),
            None,
        )
        if prior != v:
            out.append([i, v])
    calls = len(events) - events.count(None)
    return [out, [i + 1 for i, v in out], calls, calls]


def span_filter(src, spans, invert, shift):
    mask = {k + shift for a, b in spans for k in range(a, b)}
    pieces = []
    for word in re.finditer(r"\w+|[^\w]", src + "\n"):
        for on, group in it.groupby(
            range(*word.span()), key=lambda i: (i in mask) != invert
        ):
            if on:
                pieces.append("".join((src + "\n")[i] for i in group))
    return [pieces, True, True]


def sql_bundles(text, budget, barriers, suffix):
    if budget <= 0:
        return "invalid"
    out = []
    costs = []
    weight = 0
    for s in statements(text + suffix):
        n = len(
            re.findall(r"'\;'|\w+|[()+,]", re.sub(r"(?s)/\*.*?\*/|--[^\n]*", "", s))
        )
        barrier = s.split()[0].lower() in [v.lower() for v in barriers]
        costs.append(n)
        if not out or (n and weight and (barrier or weight + n > budget)):
            out.append([])
            weight = 0
        weight = budget + 1 if barrier else weight + n
        out[-1].append(s)
    return [out, costs]


def transfer_windows(edges, start, transfer, deadline, target):
    if target not in {x for e in edges for x in e[:2]}:
        return "NodeNotFound"
    # Enumerate all edge permutations, no priority queue or dominance pruning.
    candidates = []
    live = [e for e in edges if len(e) == 4]
    for k in range(len(live) + 1):
        for seq in it.permutations(live, k):
            path = ["s"]
            t = start
            for u, v, depart, duration in seq:
                if (
                    u != path[-1]
                    or v in path
                    or depart < t + (transfer if len(path) > 1 else 0)
                ):
                    break
                t = depart + duration
                path.append(v)
            else:
                if path[-1] == target and (deadline is None or t <= deadline):
                    candidates.append((t, k, path))
    if not candidates:
        return "NetworkXNoPath"
    t, _, path = min(candidates)
    return [t, path]


def vary_rollup(old, edits, cap, extra):
    if cap < 0:
        return ["invalid", True]
    names = {}
    terms = ",".join(old + (["Cookie"] if extra else [])).split(",")
    for term in map(str.strip, terms + edits):
        if term == "=":
            names.clear()
        elif term == "*":
            names = {"*": "*"}
        elif term and "*" not in names:
            if term.startswith("-"):
                names.pop(term[1:].strip().lower(), None)
            else:
                names.setdefault(term.lower(), term)
    line = "*" if len(names) > cap else ", ".join(names.values())
    return [[line] if line else [], ["a", "b"], True, True]


def version_lanes(base, versions, preview, limit):
    if limit < 0:
        return "invalid"

    # The grid contains stable versions and rc.N only.
    def rank(s):
        core, _, rc = s.split("+")[0].partition("-")
        return (*map(int, core.split(".")), not rc, int(rc[3:]) if rc else 0)

    baseline = rank(base)
    choices = {}
    for v in sorted(versions, key=lambda s: ("+" in s, s)):
        if v == "bad":
            continue
        key = rank(v)
        if (
            baseline[0] != key[0]
            or (not key[0] and key[1] != baseline[1])
            or (not preview and not key[3])
        ):
            continue
        if key > rank(choices.get(key[1], base)):
            choices[key[1]] = v
    return [[choices[m] for m in sorted(choices, reverse=True)[:limit]], True]


def weighted_batches(items, capacity, count, lanes):
    values = [v for v in items if v is not None]
    if capacity <= 0 or any(v < 0 for v in values):
        return "invalid"
    out = []
    reads = []
    i = 0
    while i < len(items):
        if items[i] is None:
            i += 1
            continue
        j = i + 1
        while (
            j < len(items)
            and items[j] is not None
            and j - i < count
            and sum(items[i:j]) < capacity
            and sum(items[i : j + 1]) <= capacity
            and (not lanes or items[i] % 2 == items[j] % 2)
        ):
            j += 1
        out.append(items[i:j])
        closed = sum(out[-1]) >= capacity or j - i == count
        reads.append(j if closed or j == len(items) else j + 1)
        i = j
    return [out, reads, values, values]


def yaml_layers(a, b, append, tail):
    first = {
        "x: 1": {"x": 1},
        "x: [a, null]\ny: {z: 3}": {"x": ["a", None], "y": {"z": 3}},
        "x: &cfg {v: 1}\ny: *cfg": {"x": {"v": 1}, "y": {"v": 1}},
        "x: {a: 2}\ny: [1]": {"x": {"a": 2}, "y": [1]},
        "null": {},
    }
    out = first[a]
    if b == "[one]":
        return ["invalid", True, True]
    if b == "x: 2":
        out["x"] = 2
    if b.startswith("x: {"):
        out["x"] = (out["x"] if isinstance(out.get("x"), dict) else {}) | {"v": 4}
    if b.startswith("x: ["):
        out["x"] = (out["x"] if append and isinstance(out.get("x"), list) else []) + [
            "b",
            None,
        ]
    if b.startswith("x: null"):
        out.pop("x", None)
        out["y"] = (out["y"] if append and isinstance(out.get("y"), list) else []) + [2]
    if tail:
        out["y"] = (out["y"] if isinstance(out.get("y"), dict) else {}) | {"extra": 5}
    return [out, True, True]


def yaml_manifest(rows, size, defaults, _write):
    if size <= 0:
        return "invalid"
    docs = []
    for i in range(0, len(rows), size):
        items = []
        for j in range(i, min(i + size, len(rows))):
            state = defaults.copy()
            for record in rows[:j]:
                for k in record.get("_carry", []):
                    if k in record:
                        state[k] = record[k]
            items.append(
                {
                    k: v
                    for k, v in (state | rows[j]).items()
                    if k != "_carry" and v is not None
                }
            )
        docs.append({"offset": i, "items": items})
    return [docs, True, True, True]


def check():
    root = Path(__file__).resolve().parent
    data = json.loads((root / "controls.json").read_text())
    failures = []
    count = 0
    for name, body in data.items():
        tree = ast.parse((root / "specs" / (name + ".py")).read_text())
        (axes,) = [
            ast.literal_eval(x.value)
            for x in tree.body
            if isinstance(x, ast.Assign) and x.targets[0].id == "axes"
        ]
        for i, (case, expected) in enumerate(
            zip(it.product(*axes), body["outputs"], strict=True)
        ):
            value = {"result": globals()[name](*case)}
            if json.dumps(value, sort_keys=True) != json.dumps(
                expected, sort_keys=True
            ):
                failures.append((name, i, case, value, expected))
            count += 1
    if failures:
        for name in sorted({f[0] for f in failures}):
            print(next(f for f in failures if f[0] == name))
        raise ValueError(f"{len(failures)} disagreements")
    if len(data) != 24 or count != 3998:
        raise ValueError("incomplete model coverage")
    print("Separate finite models reproduce all", count, "expected outputs.")


if __name__ == "__main__":
    check()
