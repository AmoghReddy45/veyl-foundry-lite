import copy
import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import analyze
import collect
from design import (
    ROOT,
    approve,
    check_freeze,
    fingerprint,
    load,
    plan,
    probabilities,
    save,
)
from replay import validate_cells
from workflows import JOBS
import reference


class StudyTest(unittest.TestCase):
    def test_locked_protocol_and_all_labels(self):
        check_freeze()
        reference.check()
        self.assertEqual(len({k for *_, k in plan(JOBS)}), 48)
        self.assertEqual(len({seed for _, _, seed, _ in plan(JOBS)}), 48)

    def test_blind_prompts(self):
        for w in JOBS.values():
            altered = copy.deepcopy(w)
            altered.update(boundary=-1, why="private text", pool="do not expose")
            self.assertEqual(
                collect.request(w), collect.request(dict(altered, audit=[]))
            )
            self.assertEqual(
                collect.audit_request(w),
                collect.audit_request(dict(altered, visible=[])),
            )
            self.assertNotEqual(
                collect.request(w), collect.request(dict(w, visible=[]))
            )
            self.assertNotEqual(
                collect.audit_request(w), collect.audit_request(dict(w, audit=[]))
            )

    def test_third_check_invalid_withholds(self):
        self.assertEqual(collect.parse_review("unknown"), [None] * 6)
        self.assertEqual(collect.parse_review("[[1],[2]]"), [None] * 6)
        self.assertEqual(
            collect.parse_review("[[true],[],[],[],[],[]]"), [None, [], [], [], [], []]
        )
        self.assertEqual(
            collect.parse_review("```json\n[[],[],[],[],[],[]]\n```"), [[]] * 6
        )

    def test_one_answer_and_tied_maxima(self):
        rows = [
            [{"value": [n]} for n in row]
            for row in [
                [0] * 6,
                [1, 1, 1, 0, 0, 0],
                [1, 1, 2, 0, 0, 0],
                [2, 3, 1, 0, 0, 0],
            ]
        ]
        weights, pairs = probabilities(JOBS["queue"], rows)
        self.assertEqual(pairs, [5, 5, 5, 0, 0, 0])
        self.assertEqual(weights["disagreement"], [Fraction(1, 3)] * 3 + [0] * 3)
        self.assertTrue(all(sum(v) == 1 for v in weights.values() if v))
        self.assertEqual(
            approve(rows[1], [[1], [2], [1], [1], [1], [1]], weights["disagreement"]),
            Fraction(2, 3),
        )
        self.assertEqual(
            approve(rows[1], [[1], [2], [1], [1], [1], [1]], weights["random"]),
            Fraction(1, 3),
        )

    def test_error_is_no_answer_and_all_tied_fallback(self):
        x = [{"error": "timeout"}] * 6
        y = [{"error": "ValueError"}] * 6
        w, s = probabilities(JOBS["queue"], [x, y])
        self.assertEqual(s, [0] * 6)
        self.assertEqual(w["random"], w["disagreement"])
        self.assertEqual(w["random"], w["disputed"])
        self.assertEqual(approve(x, [[]] * 6, w["random"]), 0)
        self.assertEqual(
            probabilities(JOBS["queue"], [x, [{"value": []}] * 6])[1], [1] * 6
        )
        with self.assertRaises(ValueError):
            probabilities(JOBS["queue"], [x[:-1]])

    def test_undefined_denominators(self):
        metrics = analyze.gate_metrics([], [])
        self.assertIsNone(metrics["wrong_per_visible"])
        self.assertIsNone(metrics["approval"])
        self.assertIsNone(analyze.gate_metrics([1], [True])["false_approval_rate"])
        self.assertIsNone(
            analyze.gate_metrics([1], [False])["rejection_of_audit_passers"]
        )
        self.assertIsNone(analyze.paired([])["mean"])

    def test_equal_weight_over_workflows(self):
        a = analyze.gate_metrics([1, 1, 1], [False, True, True])
        b = analyze.gate_metrics([1], [False])
        self.assertAlmostEqual(
            analyze.mean([a["wrong_per_visible"], b["wrong_per_visible"]]), 2 / 3
        )
        self.assertEqual(a["false_approval_rate"], 1)

    def test_exact_sign_test_ignores_ties(self):
        one = analyze.paired([1] * 6 + [0, 0])
        self.assertEqual(one["p"], 2 / 64)
        self.assertEqual(one["leave_one_out"], [5 / 7, 6 / 7])
        self.assertEqual(analyze.paired([0] * 8)["p"], 1)
        self.assertEqual(analyze.paired([1, 1, -1])["p"], 1)

    def test_reject_invalid_observations(self):
        for c in (
            {"value": [True]},
            {"value": [0.0]},
            {"value": 1},
            {"value": [], "error": "x"},
            {},
        ):
            with self.assertRaises(ValueError):
                validate_cells([c], 1)
        validate_cells([{"value": []}, {"error": "timeout"}], 2)

    def test_source_extraction_and_repair_limit(self):
        class Fake:
            def generate(self, messages, seed):
                return {
                    "text": "```python\ndef solve(rows):return []\n```",
                    "seed": seed,
                }

        with patch.object(collect, "execute", return_value={"value": []}):
            result = collect.solve(Fake(), JOBS["stock"], 12)
        self.assertEqual(len(result["turns"]), 2)
        self.assertEqual(result["source"], "def solve(rows):return []\n")

    def test_digest_change_detected_before_analysis(self):
        with TemporaryDirectory() as t:
            p = Path(t)
            save(p / "result.json", {"observed": 1})
            save(p / "manifest.json", analyze.manifest(p))
            self.assertEqual(
                load(p / "manifest.json")["result.json"], fingerprint({"observed": 1})
            )
            (p / "result.json").write_text('{"observed":2}')
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                analyze.verify(p)

    def test_labels_do_not_leak_into_scoring_inputs(self):
        public = {"value": [1]}
        with patch.object(
            analyze, "survivors", return_value={"a": {"job": "queue", "source": "s"}}
        ):
            pool = {"a": [public] * 6}
            audit = {"a": [public] * 6}
            gold = load(ROOT / "traces.json")
            third = {k: r[1] for k, r in gold.items()}
            report = analyze.compare({}, pool, audit, gold, third)
            changed = copy.deepcopy(gold)
            changed["queue"][0] = [[1]] * 6
            second = analyze.compare({}, pool, audit, changed, third)
            self.assertEqual(
                report["workflows"]["queue"]["picks"],
                second["workflows"]["queue"]["picks"],
            )
            self.assertNotEqual(
                report["methods"]["random"]["accepted"],
                second["methods"]["random"]["accepted"],
            )
            self.assertEqual(report["included"], 1)
