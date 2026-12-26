"""Portable study invariants. Never import or execute candidate source."""

import difflib
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path

from parents import ROOT, PINS, read, digest
from bench import program
from decisions_history import choices, decide, compare, METHODS
from episodes import panel, compile_log, PROBES, RESERVED, execute
from evaluate_history import restore, gate
from run_trial import TASKS, ORDER, verify
from recount import options


class DesignTests(unittest.TestCase):
    def test_protocol(self):
        verify()
        self.assertEqual(Counter(n for k, n in ORDER), {n: 3 for n in PINS})
        self.assertEqual(
            [set(n for k, n in ORDER[i : i + 10]) for i in (0, 10, 20)], [set(PINS)] * 3
        )
        for j in TASKS.values():
            compile(j["public"], "example", "exec")
            self.assertNotIn("checkpoint()", j["public"])
            self.assertNotIn("RESERVED", j["request"])

    def test_case_balance(self):
        cases = panel()
        self.assertEqual(set(cases), {"probe", "reserved"})
        scripts = set(s for s, limit, top in cases["reserved"])
        self.assertEqual(len(scripts), 42)
        self.assertEqual(len(set(cases["reserved"])), 252)
        self.assertEqual(set(PROBES) & scripts, set())
        self.assertEqual({len(v) for v in RESERVED.values()}, {6})
        for script in scripts:
            cells = {(k, t) for s, k, t in cases["reserved"] if s == script}
            self.assertEqual(cells, {(k, t) for k in (1, 2, 3) for t in [False, True]})

    def test_controls(self):
        control = read(ROOT / "controls.json")
        self.assertEqual(set(control), set(PINS))
        for name, body in control.items():
            self.assertEqual(body["parent"], "AttributeError")
            for phase, cases in panel().items():
                rows = body[phase]
                self.assertEqual(len(rows["expected"]), len(cases))
                self.assertFalse(any("error" in r for r in rows["expected"]))
                for fault in ("leaky", "skip_undo"):
                    self.assertTrue(rows[fault])
                    self.assertEqual(sorted(set(rows[fault])), rows[fault])
                    self.assertLess(max(rows[fault]), len(cases))
            for answer in body["probe"]["expected"]:
                self.assertEqual(digest(answer["fresh"]), digest(answer["retained"]))

    def test_candidates_receive_no_reference_or_erased_logs(self):
        for name in PINS:
            for phase, side in [
                ("probe", "fresh"),
                ("probe", "retained"),
                ("reserved", None),
            ]:
                candidate = program(name, phase, "candidate", side)
                compile(candidate, "exercise", "exec")
                self.assertNotIn("def reference(", candidate)
                self.assertNotIn("def checkpoint(", candidate)
                self.assertNotIn("controls.json", candidate)
                if phase == "probe":
                    self.assertNotIn(RESERVED["evict"][0], candidate)
                else:
                    self.assertNotIn(repr(PROBES[0]), candidate)
        with self.assertRaises(ValueError):
            program("rich", "probe", "candidate")

    def test_parent_roster(self):
        data = read(ROOT / "parents.json")
        self.assertEqual(set(data), set(PINS))
        self.assertEqual(
            Counter(v for r in data.values() for v in r["tests"].values()),
            {"passed": 2055, "skipped": 2},
        )


class StateTests(unittest.TestCase):
    def test_erase_failed_branch(self):
        self.assertEqual(compile_log("(a)[b(c)]", 2), ([1], []))
        self.assertEqual(compile_log("(a)(b)-[ac]+", 2), ([1, 4], [True, True]))
        self.assertEqual(compile_log("(a)(b)-(a)+", 2), ([1, 8], [True, False]))

    def test_nested_success_is_one_slot(self):
        self.assertEqual(compile_log("(a(b)c)--", 3), ([], [True, False]))
        self.assertEqual(compile_log("(a)(b)(c)---", 1), ([1, 4], [True, False, False]))
        self.assertEqual(compile_log("(a[bc]!)", 1), ([1], ["busy", "busy"]))
        self.assertEqual(compile_log("(a)()-", 1), ([1], [True]))

    def test_bad_scripts(self):
        for text in ["(a]", "[b", "!", "a", "(-)", "(X)"]:
            with self.assertRaises(ValueError):
                compile_log(text, 2)

    def test_operational_and_symbolic_on_a_small_client(self):
        # A third client, not part of the panel, with a live list and tag.
        def fixture(seed):
            target = {"events": [seed], "tag": None}

            def handle():
                return target["events"]

            def append(v, x):
                v.append(x)

            def replace(x):
                target["events"] = [x]

            def other(x):
                target["tag"] = x

            def checkpoint():
                ref, values, tag = handle(), handle()[:], target["tag"]

                def restore_client():
                    ref[:] = values
                    target.update(events=ref, tag=tag)

                return restore_client

            def report():
                return [list(handle()), target["tag"]]

            return (
                target,
                None,
                handle,
                append,
                replace,
                other,
                list,
                report,
                checkpoint,
            )

        for phase, cases in panel().items():
            predicted = execute(
                fixture,
                [(*r, compile_log(r[0], r[1])) for r in cases],
                phase,
                "erase",
                None,
            )
            observed = execute(fixture, cases, phase, "reference", None)
            self.assertEqual(predicted, observed)
            self.assertTrue(all("error" not in row for row in observed))
            for fault in ("leaky", "skip_undo"):
                self.assertNotEqual(
                    predicted, execute(fixture, cases, phase, fault, None)
                )


class DecisionTests(unittest.TestCase):
    def test_probe_costs_and_ties(self):
        control = read(ROOT / "controls.json")
        obs = {
            s: [{"value": r[s]} for r in control["click"]["probe"]["expected"]]
            for s in ("fresh", "retained")
        }
        alternative = {s: [dict(v) for v in vals] for s, vals in obs.items()}
        alternative["retained"][1] = {"error": "A"}
        alternative["retained"][3] = {"error": "B"}
        plan = choices(["a", "b"], {"a": obs, "b": alternative})
        self.assertEqual(plan, {"fresh": list(range(6)), "retained": [1, 3]})
        self.assertEqual(
            plan["retained"], options([obs["retained"], alternative["retained"]])
        )
        decisions = decide("click", alternative, plan, False, control)
        self.assertEqual(set(decisions), set(METHODS))
        self.assertEqual(decisions["regression"], 0)
        self.assertEqual(decisions["random_retained"], Fraction(2, 3))
        self.assertEqual(decisions["disagreement_retained"], 0)
        self.assertEqual(decisions["fresh"], 1)
        self.assertEqual(decisions["all_both"], 0)

    def test_switch_and_retention_guard(self):
        ctrl = read(ROOT / "controls.json")
        rows = {}
        obs = {}
        audits = {}
        for name in PINS:

            def add(key, passes, name=name):
                answers = [
                    {"value": v["fresh"]} for v in ctrl[name]["probe"]["expected"]
                ]
                rows[key] = {"patch": key, "name": name}
                obs[key] = {
                    "fresh": answers,
                    "retained": [{"error": "lost"}] + answers[1:],
                }
                audits[key] = {"misses": [] if passes else [1], "failed": []}

            add(name, False)
        selected = {"gates": rows, "observations": obs}
        a = compare(selected, audits)
        self.assertTrue(a["switch"])
        self.assertEqual(a["test"]["win"], 10)
        self.assertEqual(a["methods"]["all_both"]["runs"], 120)
        self.assertEqual(a["methods"]["all_both"]["answers"], 60)
        add("good", True)
        self.assertFalse(compare(selected, audits)["switch"])

    def test_json_identity(self):
        self.assertNotEqual(digest(1), digest(True))
        self.assertNotEqual(digest(1.0), digest(1))
        self.assertEqual(digest({"a": 1, "b": 2}), digest({"b": 2, "a": 1}))

    def test_patch_and_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = "src/click/core.py"
            (root / name).parent.mkdir(parents=True)
            (root / name).write_text("x=1\n")
            diff = "".join(
                difflib.unified_diff(["x=1\n"], ["x=2\n"], "a/" + name, "b/" + name)
            )
            entry = {
                "job": "click",
                "disallowed_changes": 0,
                "changes": {name: [[0, 1, ["x=2\n"]]]},
                "diff": diff,
            }
            seen = {"result": TASKS["click"]["expected"]}
            self.assertEqual(restore(root, entry), {name: "x=2\n"})
            self.assertEqual(gate(entry, seen)["status"], "pass")
            self.assertIsNone(gate({**entry, "disallowed_changes": 1}, seen)["patch"])
            self.assertIsNone(gate(entry, {"error": "AttributeError"})["patch"])
            for item in (
                {"changes": {"../path": []}},
                {"diff": "bad"},
                {"changes": {name: [[0, 99, []]]}},
            ):
                with self.assertRaises(ValueError):
                    restore(root, {**entry, **item})


class ReleaseTests(unittest.TestCase):
    def test_changed_file_even_with_rebuilt_manifest(self):
        from history_report import verify as check, manifest
        from parents import store
        import shutil

        with tempfile.TemporaryDirectory() as tmp:
            folder = shutil.copytree(ROOT / "records", Path(tmp) / "evidence")
            report = folder / "unreviewed.csv"
            report.write_text(report.read_text().replace(",pending,", ",pass,", 1))
            with self.assertRaisesRegex(ValueError, "inventory"):
                check(folder)
            (folder / "manifest.json").unlink()
            store(folder / "manifest.json", manifest(folder))
            with self.assertRaisesRegex(ValueError, "CSV drift"):
                check(folder)

    def test_separation(self):
        from queue_review import prepare

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "queue"
            prepare(folder)
            mapping = read(folder / "coordinator/key.json")
            packets = list((folder / "review").glob("*.json"))
            self.assertEqual({p.stem for p in packets}, set(mapping))
            self.assertEqual(len(mapping), 30)
            for p in packets:
                q = read(p)
                self.assertEqual(
                    set(q),
                    {
                        "case",
                        "source",
                        "revision",
                        "request",
                        "example",
                        "diff",
                        "review",
                    },
                )
                self.assertEqual(q["case"], p.stem)
                self.assertTrue(all(v is None for v in q["review"].values()))
                self.assertNotIn(mapping[p.stem]["patch"], p.read_text())
            with self.assertRaises(FileExistsError):
                prepare(folder)

    def test_exploratory_programs(self):
        from roundtrip import differences, expand, verify as check

        a = {"start": {"x": 1}, "commit": {"x": 2}}
        b = expand(a)
        self.assertEqual(b["undo"], b["abort"])
        self.assertEqual(b["commit"], b["redo"])
        self.assertEqual(differences(b, {**b, "abort": {"x": True}}), ["abort.x"])
        self.assertEqual(check(), {n: [] for n, _ in ORDER})

    def test_altered_mutation_record_rejected(self):
        from mutation import locked, validate

        data = read(ROOT / "calibration.json")
        keys = locked(ROOT / "records")[2]
        t = data[next(iter(keys))]["branch"]
        t["reserved"]["misses"].append(252)
        with self.assertRaisesRegex(ValueError, "invalid index"):
            validate(data, keys)

    def test_suite_ties_against_exhaustive_search(self):
        from itertools import combinations
        from random import Random
        from transfer import minimum, optimal_distribution, expected_uniform

        rng = Random(4119)
        for size in range(1, 9):
            for _ in range(30):
                subsets = [
                    [j for j in range(size) if rng.randrange(3) == 0] for i in range(7)
                ]
                train, test = subsets[:4], subsets[4:]
                for k in range(size + 1):
                    possible = list(combinations(range(size), k))
                    good = [
                        s for s in possible if all(set(s) & set(r) for r in train if r)
                    ]
                    if good:
                        break

                def score(s):
                    return sum(bool(set(s) & set(r)) for r in test)

                self.assertEqual(minimum(train, size), list(good[0]))
                self.assertEqual(
                    optimal_distribution(train, test, size, k),
                    Counter(map(score, good)),
                )
                self.assertEqual(
                    expected_uniform(test, size, k),
                    Fraction(sum(map(score, possible)), len(possible)),
                )

    def test_all_control_suites_on_primary_records(self):
        from transfer import verify as rederive

        report = rederive()
        self.assertEqual(report["in_sample"]["suite"], [103, 215, 223])
        self.assertEqual(report["in_sample"]["optima"], 144)
        for key, totals in [
            ("hold_out_project", (180, 180, 180)),
            ("hold_out_fault", (45, 30, 150)),
        ]:
            rows = list(report[key].values())
            self.assertEqual(
                tuple(sum(row[k] for row in rows) for k in ("caught", "min", "max")),
                totals,
            )
        self.assertEqual(report["hold_out_fault"]["nested"]["max"], 0)
