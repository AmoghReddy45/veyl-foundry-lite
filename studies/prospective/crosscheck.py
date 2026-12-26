"""Independent enumeration from JSON, without importing the study implementation."""

import hashlib
import itertools
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent


def encode(x):
    return json.dumps(
        x, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def sha(x):
    return hashlib.sha256(encode(x)).hexdigest()


def read(file):
    return json.loads(file.read_text())


def equal(observed, expected):
    if observed == expected:
        return
    if (
        isinstance(observed, (int, float))
        and isinstance(expected, (int, float))
        and abs(expected - observed) < 1e-8
    ):
        return
    raise ValueError(
        "independent calculation differs: "
        + str(observed)[:90]
        + " vs "
        + str(expected)[:90]
    )


def draw(seed, task, n, pool):
    ranked = sorted((sha([seed, task, i]), i) for i in range(1, n) if i not in pool)
    return [i for _, i in ranked[:24]]


def rules(values, lengths):
    pairs = []
    for i in range(6):
        distinct = 0
        for a, b in itertools.combinations(values, 2):
            x = encode(a[i]) if "result" in a[i] else None
            y = encode(b[i]) if "result" in b[i] else None
            distinct += x != y
        pairs.append(distinct)
    return pairs, {
        "visible": [[]],
        "all_six": [list(range(6))],
        "random": [[i] for i in range(6)],
        "boundary": [[0]],
        "longest": [[lengths.index(max(lengths))]],
        "disputed": [[i] for i in range(6) if pairs[i] or not sum(pairs)],
        "disagreement": [[i] for i in range(6) if pairs[i] == max(pairs)],
    }


def verify(folder):
    data = read(folder / "results.json")
    control = read(ROOT / "controls.json")
    design = read(ROOT / "design-lock.json")
    seed = read(ROOT / "draw.json")["receipt_commit"]
    receipt = read(ROOT / "receipt.json")
    selection = read(folder / "selection.json")
    equal(sha(selection), receipt["selection"])
    equal(sha(design), receipt["design"])
    equal(receipt["design"], read(ROOT / "commitment.json")["design"])
    entries = {k: read(folder / "attempts" / (k + ".json")) for k in design["order"]}
    equal(sha(entries), receipt["sessions"])
    equal(len(entries), 72)
    equal(len(control), 24)
    rosters = read(ROOT / "parents.json")
    matrix = read(ROOT / "scenarios.json")
    eligible = defaultdict(list)
    expected_counts = Counter()
    for k, t in entries.items():
        name = t["job"]
        expected_counts[name] += 1
        row = selection["gates"][k]
        ok = (
            bool(t["diff"])
            and not t["disallowed_changes"]
            and encode(row["visible"]) == encode(control[name]["outputs"][0])
        )
        equal(ok, row["qualified"])
        if ok:
            v = sha([name, t["diff"]])
            equal(v, row["patch"])
            eligible[name].append(v)
    equal(dict(expected_counts), {n: 3 for n in control})
    equal(sum(map(len, eligible.values())), receipt["eligible"])
    outcomes = {}
    additional = read(ROOT / "challenge.json")
    contract = read(folder / "challenge-results.json")["outcomes"]
    complete = questions = extra = 0
    for name, ref in control.items():
        meta = matrix[name]
        sample = draw(seed, name, len(ref["outputs"]), ref["pool"])
        equal(sample, data["workflows"][name]["sample_ids"])
        equal(len(sample), 24)
        equal(len(set(sample + ref["pool"] + [0])), 31)
        ids = [i for i in range(1, len(ref["outputs"])) if i not in ref["pool"]]
        expected_by_id = {i: encode(ref["outputs"][i]) for i in ids}
        for patch in set(eligible[name]):
            raw = read(folder / "audit" / (patch + ".json"))
            equal(raw["task"], name)
            actual = dict(zip(ids, map(encode, raw["outcomes"]), strict=True))
            sampled = all(expected_by_id[i] == actual[i] for i in sample)
            all_ok = actual == expected_by_id
            events = rosters[meta["repository"]]["tests"].copy()
            for test in raw["failed"]:
                equal(events[test], "passed")
                events[test] = "failed"
            equal(sha(events), raw["events"])
            clean = not raw["failed"]
            outcomes[patch] = {
                "sample_only": sampled,
                "primary": clean and sampled,
                "census": clean and all_ok,
            }
        for patch in eligible[name]:
            probes_ok = all(
                encode(selection["observations"][patch][k]) == encode(ref["outputs"][j])
                for k, j in enumerate(ref["pool"])
            )
            extra_ok = encode(contract[patch]) == encode(
                {"result": additional[name]["expected"]}
            )
            complete += outcomes[patch]["census"] and probes_ok and extra_ok
            questions += probes_ok
            extra += extra_ok
    equal(complete, data["totals"]["all_clear"])
    equal(extra, data["totals"]["additional"])
    equal(questions, data["totals"]["questions_passed"])
    equal(len(outcomes), receipt["distinct"])
    for mode in ["primary", "sample_only", "census", "informative", "unique"]:
        report = data["comparisons"][mode]
        totals = Counter()
        retained = Counter()
        delta = defaultdict(list)
        coverage = passed = 0
        for n, patches in eligible.items():
            if mode == "unique":
                patches = sorted(set(patches))
            if not patches:
                continue
            values = [selection["observations"][v] for v in patches]
            key = [control[n]["outputs"][i] for i in control[n]["pool"]]
            lengths = [len(encode(x)) for x in matrix[n]["questions"]]
            pairs, strategies = rules(values, lengths)
            if mode == "informative" and not max(pairs):
                continue
            truth = [outcomes[v].get(mode, outcomes[v]["primary"]) for v in patches]
            coverage += len(truth)
            passed += sum(truth)
            local = report["tasks"][n]
            equal(pairs, local["pairs"])
            wrong = {}
            for method, variants in strategies.items():
                prob = [
                    mean(
                        all(encode(row[i]) == encode(key[i]) for i in option)
                        for option in variants
                    )
                    for row in values
                ]
                bad = sum(x for x, y in zip(prob, truth) if not y)
                good = sum(x for x, y in zip(prob, truth) if y)
                wrong[method] = bad
                totals[method] += bad
                retained[method] += good
                equal(bad, local["metrics"][method]["wrong"])
                equal(good, local["metrics"][method]["retained"])
            delta[matrix[n]["repository"]].append(
                (wrong["boundary"] - wrong["disagreement"]) / len(patches)
            )
        for m in report["strategies"]:
            equal(totals[m], report["strategies"][m]["wrong"])
            equal(retained[m], report["strategies"][m]["retained"])
        equal(coverage, report["n"])
        equal(passed, report["passed"])
        means = [mean(d) for d in delta.values()]
        equal(mean(means) if means else None, report["paired"]["delta"])
        signs = [v for v in means if abs(v) > 1e-10]
        if signs:
            a = sum(1 for v in signs if v > 0)
            distance = abs(2 * a - len(signs))
            p = mean(
                abs(sum(v)) >= distance
                for v in itertools.product((-1, 1), repeat=len(signs))
            )
        else:
            p = 1
        equal(p, report["paired"]["p"])
    print(
        "Reconstructed the draw, upstream decisions, seven rules and five analyses by independent enumeration."
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "records")
