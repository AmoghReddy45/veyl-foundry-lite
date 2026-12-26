"""Offline invariants. No calls to generated code, upstream libraries or hosted agents."""

import difflib
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from cohort import check, prompts, schedule
from crosscheck import draw as independent_draw
from crosscheck import rules
from decisions import plan, summarize
from design import SPECS, domain, indices, runner
from lab import PINS, PRIOR, ROOT, digest, read
from measure import gate, remaining, restore


class ExposureTests(unittest.TestCase):
    def test_public_lock(self):
        check()
        self.assertEqual(len(PINS), 12)
        self.assertEqual(len(SPECS), 24)
        self.assertEqual(
            Counter(name for key, name in schedule()), {n: 3 for n in SPECS}
        )
        self.assertFalse(
            {p["repo"] for p in PINS.values()}
            & {p["repo"] for p in read(PRIOR / "pins.json").values()}
        )

    def test_public_program_contains_only_one_call(self):
        for name, job in prompts().items():
            text = job["public"]
            self.assertNotIn("def install", text)
            self.assertNotIn("controls.json", text)
            self.assertTrue(
                text.endswith("result=exercise(" + repr(domain(SPECS[name])[0]) + ")")
            )
            compile(text, "visible_check.py", "exec")

    def test_disjoint_predictions_and_holdout(self):
        control = read(ROOT / "controls.json")
        vectors = read(ROOT / "scenarios.json")
        for n, spec in SPECS.items():
            grid = domain(spec)
            pool = indices(n)
            self.assertEqual(
                vectors[n],
                {"repository": spec.repo, "questions": [grid[i] for i in pool]},
            )
            self.assertEqual(len(control[n]["outputs"]), len(grid))
            self.assertEqual(control[n]["outputs"][0], {"result": spec.anchor})
            self.assertEqual(control[n]["pool"], pool)
            for seed in ("0" * 40, "f" * 40):
                sample = indices(n, seed)
                self.assertEqual(sample, independent_draw(seed, n, len(grid), pool))
                self.assertEqual(len(set(sample + pool + [0])), 31)
                self.assertLessEqual(set(sample), set(remaining(n)))

    def test_semantic_mutants_are_nonvacuous(self):
        data = read(ROOT / "controls.json")
        for n, s in SPECS.items():
            self.assertNotIn(0, data[n]["witnesses"])
            self.assertTrue(set(remaining(n)) & set(data[n]["witnesses"]))
            clean = runner(s, [], True)
            altered = runner(s, [], True, True)
            self.assertNotEqual(clean, altered)
            compile(altered, "mutant", "exec")

    def test_parent_rosters(self):
        rosters = read(ROOT / "parents.json")
        self.assertEqual(set(rosters), set(PINS))
        tests = Counter(v for x in rosters.values() for v in x["tests"].values())
        self.assertEqual(tests, {"passed": 1580, "skipped": 4})

    def test_separate_contract_controls(self):
        probes = read(ROOT / "challenge.json")
        results = read(ROOT / "challenge-controls.json")
        self.assertEqual(set(probes), set(SPECS))
        deviating = []
        for n, case in probes.items():
            key = digest({"result": case["expected"]})
            self.assertNotEqual(digest(results[n]["parent"]), key)
            if digest(results[n]["reference"]) != key:
                deviating.append(n)
        self.assertEqual(deviating, ["yaml_manifest"])
        saved = read(ROOT / "reference-check.json")
        self.assertEqual(saved["before"], results["yaml_manifest"]["reference"])
        self.assertEqual(
            saved["after"], {"result": probes["yaml_manifest"]["expected"]}
        )
        self.assertEqual(
            saved["grid"],
            digest(read(ROOT / "controls.json")["yaml_manifest"]["outputs"]),
        )


class PatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.file = "src/requests/models.py"
        target = self.path / self.file
        target.parent.mkdir(parents=True)
        old = ["x=2\n", "y=3\n"]
        target.write_text("".join(old))
        new = ["x=1\n", "y=3\n", "z=4\n"]
        self.t = {
            "job": "dispatch_query",
            "diff": "".join(
                difflib.unified_diff(old, new, "a/" + self.file, "b/" + self.file)
            ),
            "changes": {self.file: [[0, 1, ["x=1\n"]], [2, 2, ["z=4\n"]]]},
            "disallowed_changes": 0,
        }

    def test_patch_matches_capture(self):
        self.assertEqual(restore(self.path, self.t)[self.file], "x=1\ny=3\nz=4\n")
        self.assertEqual((self.path / self.file).read_text(), "x=2\ny=3\n")

    def test_no_edit_outside_package(self):
        for f in [
            "../models.py",
            "/tmp/x.py",
            "src/requests/tests/a.py",
            "src/requests/../x.py",
            "visible_check.py",
            "src/requests/models.pyi",
        ]:
            with self.subTest(path=f), self.assertRaises(ValueError):
                restore(self.path, {**self.t, "changes": {f: []}})

    def test_tampered_patch(self):
        with self.assertRaises(ValueError):
            restore(self.path, {**self.t, "diff": "invented"})
        self.t["changes"][self.file] = [[0, 2, []], [1, 2, []]]
        with self.assertRaises(ValueError):
            restore(self.path, self.t)

    def test_gate_scope_matters_even_with_exact_output(self):
        result = {"result": SPECS[self.t["job"]].anchor}
        self.assertTrue(gate(self.t, result)["qualified"])
        for change in ({"disallowed_changes": 1}, {"changes": {}}):
            self.assertFalse(gate({**self.t, **change}, result)["qualified"])
        for invalid in (
            {"invalid": "compile"},
            {"error": "RuntimeError"},
            {"result": 0},
        ):
            self.assertFalse(gate(self.t, invalid)["qualified"])

    def test_json_distinctions(self):
        self.assertNotEqual(digest(True), digest(1))
        self.assertNotEqual(digest([1.0]), digest([1]))
        self.assertEqual(digest({"b": 1, "a": 2}), digest({"a": 2, "b": 1}))


class SelectionTests(unittest.TestCase):
    def test_tied_maximum_and_common_errors(self):
        values = [
            [{"result": 1}] * 6,
            [{"result": 0}] * 2 + [{"result": 1}] * 4,
            [{"result": 1}] * 6,
        ]
        actual = plan("release_train", values)
        self.assertEqual(actual["choices"]["disagreement"], [0, 1])
        self.assertEqual(actual["pairs"], [2, 2, 0, 0, 0, 0])
        self.assertEqual(rules(values, [2] * 6)[0], actual["pairs"])
        errors = [[{"error": v}] * 6 for v in ("A", "B")]
        self.assertEqual(
            plan("release_train", errors)["choices"]["disagreement"], list(range(6))
        )

    def test_cluster_weighting_and_costs(self):
        data = read(ROOT / "controls.json")
        rows = {}
        pool = {}
        suites = {}
        # Two workflows in one repo and one in another. The first contributes
        # three identical failures, so session and repository averages differ.
        for n, ids in [
            ("balance_query", "abc"),
            ("bucket_query", "d"),
            ("version_lanes", "e"),
        ]:
            for k in ids:
                rows[k] = {"task": n, "qualified": True, "patch": k}
                pool[k] = [data[n]["outputs"][i] for i in indices(n)]
                suites[k] = {
                    "failed": [],
                    "sample_misses": [1] if k in "abc" else [],
                    "all_misses": [1] if k in "abc" else [],
                }
        report = summarize({"gates": rows, "observations": pool}, suites, data)
        self.assertEqual(report["repos"], 2)
        self.assertEqual(report["strategies"]["boundary"]["macro_wrong"], 0.25)
        self.assertEqual(report["strategies"]["boundary"]["wrong"], 3)
        self.assertEqual(report["strategies"]["boundary"]["executions"], 5)
        self.assertEqual(report["strategies"]["disagreement"]["executions"], 30)
        self.assertEqual(report["strategies"]["disagreement"]["answers"], 3)
        self.assertFalse(report["switch"])

    def test_empty_eligible_set(self):
        r = summarize({"gates": {}, "observations": {}}, {}, {})
        self.assertEqual(r["n"], 0)
        self.assertIsNone(r["paired"]["delta"])
        self.assertFalse(r["switch"])


class PopulationTests(unittest.TestCase):
    def test_without_replacement(self):
        from fractions import Fraction
        from coverage_curve import miss, minimum

        self.assertEqual(miss(10, 1, 3), Fraction(7, 10))
        self.assertEqual(miss(4, 2, 2), Fraction(1, 6))
        self.assertEqual(miss(4, 0, 9), 1)
        self.assertEqual(miss(4, 1, 9), 0)
        self.assertEqual(minimum(100, 1), 95)
        self.assertIsNone(minimum(7, 0))
        with self.assertRaises(ValueError):
            miss(4, 5, 3)

    def test_shared_sample_exact_mass(self):
        from fractions import Fraction
        from itertools import combinations
        from draw_sensitivity import masks, convolve

        for errors in (([1, 2], [2, 3], [3, 4]), ([1], [1], []), ([], [], [])):
            for budget in range(6):
                actual = Counter()
                for sample in combinations(range(5), budget):
                    detected = sum(
                        1 << i
                        for i, bad in enumerate(errors)
                        if set(sample).intersection(bad)
                    )
                    actual[detected] += 1
                self.assertEqual(
                    masks(5, errors, budget),
                    {bits: Fraction(v, actual.total()) for bits, v in actual.items()},
                )
        p = {0: Fraction(1, 2), 1: Fraction(1, 2)}
        self.assertEqual(convolve(p, p), {0: 0.25, 1: 0.5, 2: 0.25})


class ReleaseTests(unittest.TestCase):
    """Exercise real failure paths behind the outer manifest check."""

    @classmethod
    def setUpClass(cls):
        import shutil

        location = tempfile.TemporaryDirectory()
        cls.addClassCleanup(location.cleanup)
        cls.temp = Path(location.name)
        cls.records = cls.temp / "records"
        shutil.copytree(ROOT / "records", cls.records)

    def corrupt(self, path, change):
        import json

        raw = path.read_bytes()
        self.addCleanup(path.write_bytes, raw)
        data = read(path)
        change(data)
        path.write_text(json.dumps(data))

    def test_missing_session(self):
        from measure import inventory

        path = next((self.records / "attempts").glob("*.json"))
        self.addCleanup(path.write_bytes, path.read_bytes())
        path.unlink()
        with self.assertRaisesRegex(ValueError, "missing or extra session"):
            inventory(self.records)

    def test_question_choice_locked(self):
        from measure import verify_selection

        self.corrupt(
            self.records / "selection.json",
            lambda selection: selection["plans"].clear(),
        )
        with self.assertRaisesRegex(ValueError, "pre-draw commitment drift"):
            verify_selection(self.records)

    def test_missing_scenario(self):
        from measure import evidence

        path = next((self.records / "audit").glob("*.json"))
        self.corrupt(path, lambda record: record["outcomes"].pop())
        with self.assertRaisesRegex(ValueError, "missing outcomes"):
            evidence(self.records)

    def test_changed_roster(self):
        from measure import evidence

        path = next((self.records / "audit").glob("*.json"))
        self.corrupt(path, lambda record: record.update(events=digest({})))
        with self.assertRaisesRegex(ValueError, "test roster or skip drift"):
            evidence(self.records)

    def test_changed_observation_changes_summary(self):
        from measure import evidence

        _, _, original = evidence(self.records)
        patch = next(k for k, r in original.items() if not r["all_misses"])
        path = self.records / "audit" / (patch + ".json")
        self.corrupt(
            path,
            lambda record: record["outcomes"].__setitem__(
                0, {"error": "SyntheticError"}
            ),
        )
        _, _, altered = evidence(self.records)
        self.assertEqual(len(altered[patch]["all_misses"]), 1)
        self.assertEqual({k for k in original if original[k] != altered[k]}, {patch})

    def test_packets_hide_outcomes(self):
        from packets import packets

        dest = Path(tempfile.mkdtemp(dir=self.temp)) / "packets"
        packets(self.records, dest)
        key = read(dest / "coordinator/mapping.json")
        self.assertEqual(len(key), read(ROOT / "receipt.json")["distinct"])
        files = list((dest / "review").glob("*.json"))
        self.assertEqual({p.stem for p in files}, set(key))
        for path in files:
            row = read(path)
            self.assertEqual(
                set(row), {"case", "project", "revision", "request", "change", "human"}
            )
            self.assertEqual(row["case"], path.stem)
            self.assertTrue(all(v is None for v in row["human"].values()))
            self.assertNotIn(key[path.stem]["patch"], path.read_text())
