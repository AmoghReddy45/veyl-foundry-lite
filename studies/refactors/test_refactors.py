"""Portable tests. No agent submission is imported or executed."""

import itertools
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path

from evaluate import gate, restore
from parents import ROOT, PINS, digest, read
from run_trial import ORDER, TASKS, verify
from rules import audit_pass, choices, decide, coherent
from corpus import BOOK, panel, expand
from recount import sign, spend, valid
from check_keys import verify as verify_keys
from summarize import cost, table
from secondary import inputs


class Inventory(unittest.TestCase):
    def test_lock(self):
        verify()
        self.assertEqual(30, len(ORDER))
        self.assertEqual(Counter(n for _, n in ORDER), {n: 3 for n in PINS})
        for i in (0, 10, 20):
            self.assertEqual(set(n for _, n in ORDER[i : i + 10]), set(PINS))
        self.assertEqual(inputs(), read(ROOT / "secondary-lock.json"))

    def test_separation(self):
        controls = read(ROOT / "controls.json")
        for n, groups in panel().items():
            self.assertEqual(controls[n]["panel"], digest(groups))
            self.assertEqual(len(set(BOOK[n])), 19)
            q, a = groups["probe"], groups["reserved"]
            self.assertEqual((len(q), len(a)), (6, 26))
            self.assertGreater(
                len(q[-1]["args"][0]), max(len(v["args"][0]) for v in q[:-1])
            )
            self.assertEqual(len({c["args"][0] for c in q + a}), 32)
            compile(TASKS[n]["public"], "example", "exec")
            for c in a + q:
                self.assertNotIn(repr(c["args"][0]), TASKS[n]["public"])
                self.assertTrue(coherent(c["args"], c["answer"]))
                self.assertTrue(valid(c["args"][0], c["answer"]))

    def test_parent_roster(self):
        entries = read(ROOT / "parents.json")
        self.assertEqual(set(entries), set(PINS))
        self.assertEqual(
            Counter(v for x in entries.values() for v in x["tests"].values()),
            {"passed": 10399, "skipped": 3},
        )

    def test_projection_completeness(self):
        verify_keys()
        dropped = [
            t for v in read(ROOT / "native.json").values() for row in v for t in row[2]
        ]
        self.assertEqual(
            Counter(t.split(":")[0] for t in dropped),
            {"different": 559, "raises": 90, "same": 1},
        )

    def test_zero_width_and_crlf(self):
        item = expand("😺\n[^]→", "x", "abc", "\r\n")
        self.assertEqual(item["answer"], [[[6, 6, "[abc]"]], "😺\r\n[x][abc]"])
        self.assertEqual(
            expand("{§}", "i", "tag", "\n")["answer"], [[[1, 2, "tag: i"]], "{tag: i}"]
        )


class Comparison(unittest.TestCase):
    def test_coherent_weakness(self):
        self.assertTrue(coherent(["foo", "foo", "bar"], [[], "foo"]))
        for bad in [
            [[[0, 4, ""]], ""],
            [[[True, 2, ""]], "fo"],
            [[[1, 2, ""], [1, 2, ""]], "f"],
            [[[0, 3, "bar"]], "foo"],
            {"error": "TypeError"},
            None,
        ]:
            self.assertFalse(coherent(["foo"], bad))
            self.assertFalse(valid("foo", bad))

    def test_degenerate_disagreement(self):
        for keys in ([], ["a"], ["a", "b"]):
            choice = choices(keys, {k: [7] * 6 for k in keys})
            self.assertEqual(choice, {"ties": list(range(6)), "scores": [0] * 6})

    def test_exact_choices(self):
        raw = {
            "a": [1, 1, 2, True, 0, 0],
            "b": [2, 2, 2, 1, 0, 0],
            "c": [3, 2, 2, 1, 0, 0],
        }
        self.assertEqual(
            choices(list(raw), raw), {"scores": [3, 2, 0, 2, 0, 0], "ties": [0]}
        )

    def test_hypergeometric(self):
        cases = panel()["sqlparse"]["probe"]
        for votes in itertools.product([0, 1], repeat=6):
            outputs = [
                v["answer"] if ok else {"error": "X"} for ok, v in zip(votes, cases)
            ]
            p = decide("sqlparse", outputs, {"ties": [0, 1]}, True)
            self.assertEqual(p["disagreement"], Fraction(sum(votes[:2]), 2))
            for k in range(1, 7):
                self.assertEqual(
                    p["random_" + str(k)],
                    spend(votes, itertools.combinations(range(6), k)),
                )
            self.assertEqual(p["all_six"], p["random_6"])
            self.assertEqual(p["longest"], p["combined"])

    def test_mode_disagreements(self):
        n = "sqlparse"
        raw = [x["answer"] for x in panel()[n]["reserved"]]
        self.assertTrue(audit_pass(n, raw, False, "primary"))
        self.assertFalse(audit_pass(n, raw, False, "regression"))
        raw[-1] = [[], raw[-1][1]]
        self.assertTrue(audit_pass(n, raw, True, "lf"))
        self.assertTrue(audit_pass(n, raw, True, "text"))
        self.assertFalse(audit_pass(n, raw, True, "primary"))
        raw[0] = {"error": "X"}
        self.assertFalse(audit_pass(n, raw, True, "text"))
        with self.assertRaises(ValueError):
            audit_pass(
                n, [t["answer"] for t in panel()[n]["reserved"]][:-1], True, "primary"
            )

    def test_sign(self):
        self.assertIsNone(sign([0, 0]))
        self.assertEqual(sign([1, 1, 1, 1, 1, 1, 0]), Fraction(1, 32))
        self.assertEqual(sign([-3, 1, 0]), 1)

    def test_repository_weight_and_cost(self):
        from summarize import METHODS

        data = [
            dict(
                repository=repo, audit="fail", **{m: int(repo == "b") for m in METHODS}
            )
            for repo in "aab"
        ]
        row = table(data)["longest"]
        self.assertEqual(row["wrong_rate"], 0.5)
        self.assertEqual(row["wrong"], 1)
        self.assertEqual(cost("disagreement"), (1, 6))
        self.assertEqual((row["answers"], row["runs"]), (2, 3))

    def test_gate_and_edits(self):
        row = {
            "job": "dotenv",
            "changes": {"src/dotenv/parser.py": [[0, 1, ["b\n"]]]},
            "diff": "invalid",
            "disallowed_changes": 0,
        }
        self.assertEqual(
            gate(row, {"result": TASKS["dotenv"]["expected"]})["status"], "pass"
        )
        self.assertIsNone(
            gate(
                {**row, "disallowed_changes": 1},
                {"result": TASKS["dotenv"]["expected"]},
            )["patch"]
        )
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "src/dotenv/parser.py"
            f.parent.mkdir(parents=True)
            f.write_text("a\n")
            with self.assertRaisesRegex(ValueError, "diff mismatch"):
                restore(Path(tmp), row)
            with self.assertRaisesRegex(ValueError, "disallowed"):
                restore(Path(tmp), {**row, "changes": {"../x": []}})
