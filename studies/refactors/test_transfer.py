"""Regression checks of the offline comparison on released data."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Loading the primary suite prepends older studies to sys.path. One of them
# also defines challenge.py. Resolve this bank locally in either test order.
HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import transfer
    from transfer_report import OUT, analyze, recount
    from parents import read, store


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log, _, cls.raw, cls.plans = recount()
        cls.by_id = {r["case"]: r for r in cls.rows}

    def test_current_bank(self):
        self.assertEqual(
            Path(transfer.challenge.__file__).resolve(), HERE / "challenge.py"
        )

    def test_no_development_leak(self):
        self.assertEqual(len(self.rows), 20)
        self.assertEqual(len(self.log), 30)
        self.assertFalse(set(self.by_id) & set(transfer.REVIEWED.values()))
        for name, choice in self.plans.items():
            self.assertNotIn(choice["development"], choice["comparison"])
            self.assertEqual(len(choice["comparison"]), 2)
            self.assertEqual(
                {h for k, h in transfer.groups()[name].items() if k in self.by_id},
                set(choice["comparison"]),
            )

    def test_shared_mistake_is_invisible_to_disagreement(self):
        choice = self.plans["pygments"]
        p = self.raw[0]
        a, b = choice["comparison"]
        self.assertEqual(p[a][1], p[b][1])
        self.assertNotEqual(p[a][1], transfer.bank()["pygments"]["probe"][1]["answer"])
        self.assertEqual(choice["disagreement"]["ties"], [2])
        row = self.by_id["pygments-3"]
        self.assertEqual(
            (row["audit"], row["disagreement"], row["all_six"], row["random_1"]),
            ("fail", "1", "0", "5/6"),
        )

    def test_noop_is_detected_and_positive_control_retained(self):
        self.assertTrue(
            all(
                item[1]
                for item in read(transfer.ROOT / "transfer-keys.json")["sqlparse"]
            )
        )
        a, b = self.plans["sqlparse"]["comparison"]
        self.assertEqual(self.raw[1][a][0][0], [])
        self.assertEqual(self.raw[2][a][0], "different")
        self.assertEqual(self.raw[2][b], ["match"] * 18)

    def test_paired_inference_at_project_level(self):
        result = analyze(self.rows)
        test = result["pair"]["inference"]
        self.assertEqual((test["wins"], test["ties"], test["sign_p"]), (2, 8, 0.5))
        self.assertEqual(result["pair"]["wrong_approval_reduction"], 0.1)
        self.assertTrue(all(r["kept"] == 17 for r in result["methods"].values()))

    def test_tampered_receipt_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = read(OUT / "probes.json")
            raw[next(iter(raw))][0] = None
            store(Path(tmp) / "probes.json", raw)
            with self.assertRaisesRegex(ValueError, "receipt"):
                transfer.verify(Path(tmp), True)


if __name__ == "__main__":
    unittest.main()
