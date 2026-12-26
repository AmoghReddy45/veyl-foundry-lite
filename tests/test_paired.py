import contextlib
import io
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from foundry_lite.__main__ import main
from foundry_lite.paired import compare, load_pairs, show


class PairedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "paired.csv"
        self.columns = "case,repository,workflow,audit,a,b\n"

    def report(self, text):
        self.path.write_text(self.columns + text)
        return compare(self.path, "a", "b")

    def test_clusters_and_repeated_workflows(self):
        data = self.report(
            "1,A,w,fail,1,0\n2,A,w,fail,1,0\n3,A,y,pass,1,0\n4,B,w,pass,0,1\n"
        )
        self.assertEqual(data["by_repository"], {"A": 0.5, "B": 0})
        self.assertEqual(data["wrong_approval_reduction"], 0.25)
        self.assertEqual(data["retained_pass_change"], 0.25)
        self.assertEqual(data["strategies"]["a"]["wrong_on_labeled"], 2)
        self.assertEqual(data["inference"]["omit_one"], [0, 0.5])
        self.assertEqual(data["inference"]["labels_to_erase_direction"], 1)

    def test_random_method_and_determinism(self):
        raw = "1,A,w,fail,1/3,0.25\n2,B,w,fail,2/3,0.5\n3,C,w,fail,0,1/8\n"
        data = self.report(raw)
        self.assertAlmostEqual(data["wrong_approval_reduction"], 1 / 24)
        self.assertEqual(data, self.report("".join(reversed(raw.splitlines(True)))))
        self.assertEqual(data["inference"]["sign_p"], 1)
        reverse = compare(self.path, "b", "a")
        self.assertAlmostEqual(reverse["wrong_approval_reduction"], -1 / 24)
        self.assertEqual(reverse["inference"]["wins"], 1)
        self.assertEqual(reverse["inference"]["labels_to_erase_direction"], 1)

    def test_sign_p_uses_non_tied_repositories(self):
        data = self.report(
            "".join(f"{i},r{i},w,fail,1,0\n" for i in range(6)) + "t,z,w,fail,1,1\n"
        )
        self.assertEqual(data["inference"]["sign_p"], 2 / 64)
        self.assertEqual(data["inference"]["ties"], 1)
        self.assertEqual(data["inference"]["labels_to_erase_direction"], 6)

    def test_pending_bounds_match_exhaustive_assignments(self):
        text = "1,A,w,fail,1,0\n2,A,w,pending,0,1\n3,A,y,pending,1/3,1\n4,B,w,pending,1,0\n"
        case = self.report(text)
        self.assertIsNone(case["wrong_approval_reduction"])
        self.assertIsNone(case["retained_pass_change"])
        self.assertIsNone(case["inference"])
        self.assertEqual(case["labels"]["pending"], 3)
        self.assertIn("withheld", show(case))
        estimates = []
        for assignment in itertools.product(("pass", "fail"), repeat=3):
            completed = text
            for label in assignment:
                completed = completed.replace("pending", label, 1)
            estimates.append(self.report(completed)["wrong_approval_reduction"])
        self.assertEqual(
            case["wrong_approval_bounds"], [min(estimates), max(estimates)]
        )

    def test_ceiling_does_not_claim_equivalence(self):
        data = self.report("1,A,w,pass,1,1\n2,B,w,pass,1,1\n")
        self.assertIn("cannot be ranked", show(data))
        self.assertIsNone(data["inference"]["sign_p"])
        self.assertIsNone(data["inference"]["bootstrap95"])
        self.assertEqual(data["inference"]["labels_to_erase_direction"], 0)

    def test_one_repository(self):
        data = self.report("1,A,w,fail,0,1\n")
        self.assertIsNone(data["inference"]["omit_one"])
        self.assertIsNone(data["inference"]["bootstrap95"])
        self.assertEqual(data["inference"]["losses"], 1)

    def test_invalid_rows_fail_closed(self):
        for broken in [
            "",
            "x,a,t,fail,1,\n",
            "x,a,t,fail,1\n",
            "x,a,t,pass,0,0,0\n",
            "x,a,t,fail,1,0\nx,b,t,pass,1,0\n",
            "x,a,t,maybe,1,0\n",
            "x,a,t,pass,1,nan\n",
            "x,a,t,pass,-1,1\n",
            "x,a,t,pass,1/0,0\n",
            "x,a,t,pass,2,1\n",
            'x,a,t,pass,"1,0\n',
            "x,,t,pass,1,0\n",
            "x,a,t,pass,True,False\n",
        ]:
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                self.report(broken)

    def test_invalid_columns(self):
        for header in [
            "case,workflow,repository,audit,a,b",
            "case,repository,workflow,audit,a,b,a",
            "case,repository,workflow,audit,a",
            "case,repository,workflow,audit,a,b, ",
        ]:
            self.path.write_text(header + "\n1,A,x,pass,1,0\n")
            with self.assertRaises(ValueError):
                load_pairs(self.path, "a", "b")
        with self.assertRaises(ValueError):
            load_pairs(self.path, "a", "a")

    def test_cli_read_only(self):
        result = self.report("1,A,w,pending,1,0\n")
        args = ["compare", str(self.path), "--baseline", "a", "--candidate", "b"]
        stream = io.StringIO()
        with (
            patch("subprocess.Popen", side_effect=AssertionError),
            contextlib.redirect_stdout(stream),
        ):
            self.assertEqual(main([*args, "--json"]), 0)
        self.assertEqual(json.loads(stream.getvalue()), result)
        self.assertEqual(len(list(self.path.parent.iterdir())), 1)
        with contextlib.redirect_stderr(stream):
            self.assertEqual(main(args[:-1] + ["missing"]), 2)
