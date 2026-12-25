"""Portable tests, never execute a saved submission."""

import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from analysis import handle
from collect import ceiling, schedule, trial
from evaluate import validate
from extend import extend
from jobs import jobs
from patching import HERE, amend, digest, read
from policies import approval, choose, paired
from stateful import combined, shift
from study import check_lock, roster


class RepairTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.job = {"files": ["a.py", "b.py"], "windows": [[(1, 3)], [(1, 1)]]}
        (self.path / "a.py").write_text("x=0\ny=1\nz=2\n")
        (self.path / "b.py").write_text("v=0\n")

    def test_multiple_ranges_and_no_original_writes(self):
        changes, diff = amend(
            self.path,
            self.job,
            "@@ A 1 1\nx=2\nq=4\n@@ A 3 3\nz=4\n@@ B 1 1\nv=8\n@@ END",
        )
        self.assertEqual(changes, {"a.py": "x=2\nq=4\ny=1\nz=4\n", "b.py": "v=8\n"})
        self.assertIn("+++ b/b.py", diff)
        self.assertEqual((self.path / "b.py").read_text(), "v=0\n")

    def test_stateful_remaps_insertions_and_deletions(self):
        job = {"windows": [[(1, 2), (5, 7), (9, 12)], [(1, 2)]]}
        result = shift(job, "@@ A 1 1\nfirst\nsecond\n@@ A 5 7\n@@ B 2 2\nitem\n@@ END")
        self.assertEqual(result["windows"], [[(1, 3), (7, 10)], [(1, 2)]])
        self.assertEqual(job["windows"][0][2], (9, 12))

    def test_incremental_net_diff(self):
        net, diff = combined(
            self.path, self.job, {"a.py": "x=0\ny=1\nz=2\n", "b.py": "v=1\n"}
        )
        self.assertEqual(net, {"b.py": "v=1\n"})
        self.assertNotIn("a.py", diff)
        self.assertIn("+++ b/b.py", diff)

    def test_invalid_replies_blocked(self):
        for text in (
            "@@ A 1 1\nx=2",
            "@@ Z 1 1\nx=3\n@@ END",
            "@@ A 0 0\nx=3\n@@ END",
            "@@ A 1 2\nx=3\n@@ A 2 3\ny=0\n@@ END",
            "@@ B 1 1\nv=0\n@@ END",
            "@@ A 1 1\nx=\n@@ END",
            "@@ ../../test.py 1 1\nx=3\n@@ END",
        ):
            with self.subTest(reply=text), self.assertRaises(ValueError):
                amend(self.path, self.job, text)

    def test_frozen_controls(self):
        lock = check_lock()
        self.assertEqual(len(lock["order"]), 48)
        self.assertEqual(len(set(lock["order"])), 48)
        self.assertEqual(
            set(lock["order"]), {f"{n}-{s}" for n, _, s in schedule(jobs, False)}
        )
        self.assertEqual(lock["cap"], 2048)
        controls = read(HERE / "controls.json")
        tests = read(HERE / "tests.json")
        for name, j in jobs.items():
            self.assertGreaterEqual(len(j["files"]), 2)
            self.assertEqual(len(j["probes"]), 6)
            self.assertEqual(
                {k: j[k] for k in ("boundary", "reason", "probes")},
                read(HERE / "questions.json")[name],
            )
            x, y = controls[name]["parent"], controls[name]["target"]
            self.assertEqual(roster(x["suite"]), roster(y["suite"]))
            self.assertEqual(digest(tests[name]), y["suite"]["roster"])
            self.assertTrue(x["suite"]["failed"])
            self.assertFalse(y["suite"]["failed"])
            self.assertNotEqual(x["visible"], y["visible"])
            self.assertEqual(y["visible"], {"result": j["expected"]})

    def test_restricted_reference_patches(self):
        refs = read(HERE / "feasibility.json")
        sizes = read(HERE / "sizing.json")
        controls = read(HERE / "controls.json")
        self.assertEqual(set(jobs), set(refs))
        self.assertEqual(set(jobs), set(sizes))
        for name, job in jobs.items():
            r = refs[name]
            self.assertEqual(set(r["files"]), set(job["files"]))
            self.assertEqual(
                {
                    p
                    for p in r["changed_paths"]
                    if p.startswith("tests/") and p.endswith(".py")
                },
                set(job["tests"]),
            )
            self.assertEqual(r["tests"], controls[name]["target"]["suite"]["size"])
            self.assertEqual(r["skipped"], controls[name]["target"]["suite"]["skipped"])
            self.assertLessEqual(sizes[name], check_lock()["cap"])

    def test_budget_rule(self):
        for length, want in [(371, 2048), (1400, 3072), (2048, 3072), (4096, 4096)]:
            self.assertEqual(ceiling([{"streams": [{"generated": length}]}]), want)


class PolicyTests(unittest.TestCase):
    def test_exact_common_ties(self):
        job = jobs["jinja"]
        keys = [{"result": 1}] * 6
        wrong = [{"result": 0}] * 2 + keys[2:]
        plan = choose(job, [keys, wrong, keys])
        self.assertEqual(plan["pairs"], [2, 2, 0, 0, 0, 0])
        score = approval(wrong, keys, plan)
        self.assertEqual(score["random"], Fraction(2, 3))
        self.assertEqual(score["disagreement"], 0)
        self.assertEqual(score["visible"], 1)
        self.assertEqual(score["all_six"], 0)

    def test_single_pass_and_distinct_error_messages(self):
        job = jobs["click"]
        bad = [{"error": "x"}] * 6
        alt = [{"error": "different"}] * 6
        plan = choose(job, [bad, alt])
        self.assertEqual(plan["choices"]["disagreement"], list(range(6)))
        self.assertEqual(choose(job, [bad]), plan)
        self.assertEqual(approval(bad, [{"result": None}] * 6, plan)["random"], 0)

    def test_absent_denominator(self):
        self.assertIsNone(handle("random", [])["wrong_per_patch"])
        self.assertIsNone(
            handle("boundary", [(Fraction(1), True)])["false_approval_rate"]
        )
        self.assertIsNone(paired([])["delta"])

    def test_cost_and_wrong_approvals(self):
        pool = [(Fraction(1, 2), False), (Fraction(1), True)]
        self.assertEqual(handle("random", pool)["executions"], 2)
        self.assertEqual(handle("disputed", pool)["executions"], 12)
        self.assertEqual(
            handle("disagreement", pool)["wrong_per_patch"], Fraction(1, 4)
        )
        self.assertEqual(handle("all_six", pool)["retained"], 1)

    def test_sign_uses_clusters(self):
        self.assertEqual(paired([1] * 6 + [0] * 4)["p"], 2 / 64)
        self.assertEqual(paired([0, 0, 0])["p"], 1)
        self.assertEqual(paired([1, -1])["delta"], 0)


class PrefixTests(unittest.TestCase):
    def test_identical_turns_reuse_stream(self):
        fake = {"status": "invalid", "detail": "x"}

        class Engine:
            def generate(self, history, seed, cap):
                return {
                    "text": "unapplied",
                    "seed": seed,
                    "max_tokens": cap,
                    "generated": 6,
                    "input": 100,
                    "seconds": 1,
                }

        with (
            patch("collect.public", return_value=fake),
            patch("collect.messages", return_value=[]),
        ):
            r = trial(Path("."), Engine(), "jinja", jobs["jinja"], 42, 2048)
        self.assertEqual(len(r["streams"]), 2)
        self.assertEqual(r["arms"]["short"], r["arms"]["extended"])
        validate(r, jobs["jinja"], 42, "jinja", 2048)
        r["arms"]["extended"][0]["tokens"] = 1
        with self.assertRaises(ValueError):
            validate(r, jobs["jinja"], 42, "jinja", 2048)

    def test_divergence_gives_separate_repairs(self):
        class Engine:
            def generate(self, history, seed, cap):
                return {
                    "text": "a" * cap,
                    "prefix": "a" * 900,
                    "generated": cap,
                    "input": 12,
                    "seed": seed,
                    "max_tokens": cap,
                    "seconds": 2,
                }

        with (
            patch("collect.public", return_value={"status": "invalid", "detail": "x"}),
            patch("collect.messages", return_value=[]),
        ):
            r = trial(Path("."), Engine(), "jinja", jobs["jinja"], 42, 2048)
        validate(r, jobs["jinja"], 42, "jinja", 2048)
        self.assertEqual(len(r["streams"]), 3)
        r["streams"][0]["prefix"] = "changed"
        with self.assertRaises(ValueError):
            validate(r, jobs["jinja"], 42, "jinja", 2048)

    def test_extension_binds_parent(self):
        with self.assertRaisesRegex(ValueError, "continuation parent"):
            extend({"seed": 8}, {"prior": "different"}, 2048)


class AgentTests(unittest.TestCase):
    def test_cli_plan(self):
        from agent import plan

        design = plan()
        self.assertEqual(design, read(HERE / "agent.json"))
        self.assertEqual(len(set(design["order"])), 18)

    def test_capture_insertion_deletion_and_scope(self):
        import shutil

        from agent import allowed, capture, inventory
        from agent_audit import restore

        with TemporaryDirectory() as d:
            original = Path(d) / "base"
            path = Path("src/click/core.py")
            (original / path).parent.mkdir(parents=True)
            (original / path).write_text("a=1\nb=2\nc=3\n")
            tree = Path(d) / "edit"
            shutil.copytree(original, tree)
            before = inventory(tree)
            (tree / path).write_text("b=2\nc=3\nd=4\n")
            (tree / "visible_check.py").write_text("pass\n")
            data = capture(before, tree, original, jobs["click"])
            self.assertEqual(data["disallowed_changes"], 1)
            self.assertEqual(
                restore(original, {"job": "click", **data}),
                {str(path): (tree / path).read_text()},
            )
            with self.assertRaises(ValueError):
                restore(original, {"job": "click", **data, "diff": "fake"})
            for f in [
                "../src/click/core.py",
                "src/click/../../x.py",
                "/src/click/core.py",
                "tests/test_options.py",
                "src/click/core.pyi",
            ]:
                self.assertFalse(allowed(jobs["click"], f))
            self.assertTrue(allowed(jobs["attrs"], "src/attrs/__init__.py"))

    def test_disallowed_edit_cannot_qualify(self):
        from agent_audit import gate

        row = {
            "job": "jinja",
            "disallowed_changes": 1,
            "diff": "...",
            "changes": {"f": 1},
        }
        with self.assertRaises(ValueError):
            gate({"one": row}, {"one": {"result": jobs["jinja"]["expected"]}})

    def test_cli_capture_omits_transcript(self):
        from agent import decode_events

        with TemporaryDirectory() as d:
            log = Path(d) / "events"
            log.write_text(
                '{"type":"item.completed","item":{"type":"command_execution","command":"not published"}}\n'
                '{"type":"turn.completed","usage":{"input_tokens":31,"output_tokens":8}}\n'
            )
            self.assertEqual(
                decode_events(log),
                ({"command_execution": 1}, {"input_tokens": 31, "output_tokens": 8}),
            )


class AuditSensitivityTests(unittest.TestCase):
    def test_keyword_adapter_preserves_body(self):
        from attrs_diagnostic import named_calls

        reference = """class _ClassBuilder:
    def __init__(self, first, second):
        pass
def _transform_attrs(x, y, z):
    pass
"""
        original = """# untouched
a = _ClassBuilder(A, False)
assert _transform_attrs(C, {'v': 3}, f(1)) == 1
assert _ClassBuilder(A, second=False)
"""
        variant, sites = named_calls(original, reference)
        self.assertEqual(sites, [["_ClassBuilder", 2], ["_transform_attrs", 3]])
        self.assertEqual(
            variant,
            original.replace("A, False", "first=A, second=False").replace(
                "C, {'v': 3}, f(1)", "x=C, y={'v': 3}, z=f(1)"
            ),
        )

    def test_rich_keyword_mismatch(self):
        from rich_diagnostic import EXPECTED

        cases = read(HERE / "rich_diagnostic.json")["outcomes"]
        local = {k: v for k, v in cases.items() if k.startswith("rich-15")}
        self.assertEqual(len(local), 8)
        for k, v in local.items():
            self.assertEqual(v["positional"], EXPECTED["positional"])
            if k == "rich-15406":
                self.assertEqual(v, EXPECTED)
            else:
                self.assertFalse(v["width"])
                self.assertEqual(v["keyword"], "TypeError")
        for n in range(1, 4):
            self.assertEqual(cases["rich-" + str(n)], EXPECTED)

    def test_diagnostic_does_not_overwrite_failures(self):
        from attrs_diagnostic import verify

        verify()
        data = read(HERE / "attrs_diagnostic.json")["results"]
        self.assertEqual(data["target"]["with_names"], [])
        self.assertGreater(len(data["parent"]["different"]), 0)
        for key in ["attrs-1", "attrs-2", "attrs-3"]:
            self.assertEqual(len(data[key]["original"]), 9)
            self.assertEqual(data[key]["with_names"], [])
            self.assertEqual(data[key]["different"], [])


class ReviewTests(unittest.TestCase):
    def test_packet_omits_judgment_and_origin(self):
        from review import prepare

        with TemporaryDirectory() as d:
            out = Path(d) / "new"
            items = {
                "hidden": {
                    "name": "click",
                    "diff": "example",
                    "origins": [["codex", "click-1"]],
                }
            }
            prepare(out, items)
            key = read(out / "coordinator/key.json")
            ident = next(iter(key))
            case = read(out / "review" / (ident + ".json"))
            self.assertEqual(
                set(case),
                {
                    "case",
                    "package",
                    "parent",
                    "request",
                    "example",
                    "expected",
                    "patch",
                    "review",
                },
            )
            self.assertTrue(all(x is None for x in case["review"].values()))
            self.assertEqual(key[ident]["origins"], items["hidden"]["origins"])
            with self.assertRaises(FileExistsError):
                prepare(out, items)
