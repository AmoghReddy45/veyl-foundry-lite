import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studies.moov import reproduce as moov
from studies.moov.verify import verify

ROOT = Path(__file__).resolve().parents[1]


class BillingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = ROOT / "examples/pipeline-replay-public/public_tests"
        with patch.object(sys, "path", [str(base), *sys.path]):
            spec = importlib.util.spec_from_file_location(
                "billing_checker", base / "pipeline_replay_public_check.py"
            )
            cls.check = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.check)

    def test_numeric_types_matter(self):
        for other in (True, 1.0, "1", None):
            with self.subTest(other=other):
                self.assertIsNotNone(
                    self.check.difference([{"units": 1}], [{"units": other}])
                )
        self.assertIsNone(self.check.difference([{"units": 1}], [{"units": 1}]))

    def test_key_order_and_uniqueness(self):
        for data in ('{"z":1,"a":1}', '{"a":1,"a":1}'):
            with self.assertRaises(ValueError):
                json.loads(data, object_pairs_hook=self.check.sorted_object)

    def test_all_expected_invoices_reconcile(self):
        cases = list(self.check.cases())
        self.assertEqual(len({c.name for c in cases}), 10)
        for case in cases:
            totals = {}
            for entry in case.gold["ledger"]:
                key = entry["account_id"], entry["bill_date"]
                total, count = totals.get(key, (0, 0))
                totals[key] = total + entry["gross_cents"], count + 1
            for invoice in case.gold["invoice"]:
                key = invoice["account_id"], invoice["bill_date"]
                self.assertEqual(
                    totals.pop(key), (invoice["subtotal_cents"], invoice["line_count"])
                )
            self.assertFalse(totals)

    def test_candidate_can_be_unstable_despite_matching_original(self):
        case = next(iter(self.check.cases()))
        raw = {
            n: "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode()
            for n, rows in case.gold.items()
        }
        with patch.object(
            self.check,
            "invoke",
            side_effect=[raw, dict(raw, invoice=raw["invoice"] + b" ")],
        ):
            failures = [r["id"] for r in self.check.assess(case) if r["difference"]]
        self.assertEqual(failures, ["original.invoice_stable"])


class MoovTests(unittest.TestCase):
    def test_mutation_targeting(self):
        function = "func isCredit("
        src = "func isCredit(i int) {\ncase X, XX, Y,\n  Z, Last:\n}\n// X"
        for code in ("X", "XX", "Y", "Z", "Last"):
            mutant = moov.mutate(src, function, code)
            self.assertTrue(mutant.endswith("// X"))
            self.assertEqual(mutant.count(","), src.count(",") - 1)
        for code in ("Missing", "x"):
            with self.assertRaises(ValueError):
                moov.mutate(src, function, code)
        with self.assertRaises(ValueError):
            moov.mutate(src.replace("XX", "X"), function, "X")

    def test_coverage_and_infrastructure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events"
            for obj, code in (
                ({"Package": "a", "Action": "fail"}, 1),
                ({"Package": "a", "Action": "pass"}, 0),
                ({"Package": "a", "Action": "build-fail"}, 1),
            ):
                path.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):
                    moov.analyze(path, "upstream", {"a": "test", "b": "test"}, code)

    def test_recorded_matrix_and_corruptions(self):
        report = json.loads((moov.HERE / "results.json").read_text())
        verify(report)
        loan = report["runs"][moov.LOAN]
        with (
            patch.dict(loan["ordinary"], passed_packages=70),
            self.assertRaises(ValueError),
        ):
            verify(report)
        with patch.dict(loan["focused"], failures=[]), self.assertRaises(ValueError):
            verify(report)
        wrong_side = [
            m.replace("TotalDebit", "TotalCredit")
            for m in loan["focused"]["observations"]
        ]
        with (
            patch.dict(loan["focused"], observations=wrong_side),
            self.assertRaises(ValueError),
        ):
            verify(report)
        with patch.dict(report["runs"], {"extra": loan}), self.assertRaises(ValueError):
            verify(report)
