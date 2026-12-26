import io
import json
import shutil
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from foundry_lite.__main__ import main
from foundry_lite.runner import execute_task, parse_report, regrade, replay
from foundry_lite.schema import load_task

SAMPLE = Path(__file__).resolve().parents[1] / "examples/pipeline-replay-public"


class RunnerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.taskdir = self.base / "task"
        shutil.copytree(SAMPLE, self.taskdir)
        self.out = self.base / "runs" / "one"
        self.file = self.taskdir / "task.yaml"

    def change(self, **kwargs):
        task = yaml.safe_load(self.file.read_text())
        task.update(kwargs)
        self.file.write_text(yaml.safe_dump(task))

    def cli(self, *args):
        text = io.StringIO()
        with redirect_stderr(text), redirect_stdout(text):
            code = main(
                ["run", "--task", str(self.taskdir), "--output", str(self.out), *args]
            )
        return code

    def read(self):
        return json.loads((self.out / "log.json").read_text())

    def test_starter_failure_is_specific_and_reproducible(self):
        self.assertEqual(self.cli("--expect-fail"), 0)
        self.assertFalse(self.read()["passed"])
        self.assertTrue(self.read()["expected_failure"])
        self.assertIn("290", replay(self.out))
        self.assertIn("reject", regrade(self.out))

    def test_valid_reference_and_detect_changed_evidence(self):
        self.assertEqual(self.cli("--use-public-solution"), 0)
        self.assertEqual(len(self.read()["checks"]), 60)
        self.assertTrue(self.read()["passed"])
        self.assertIn("pass", regrade(self.out.parent / "latest"))
        for target in [
            "log.json",
            "task/fixtures/expected/invoice.jsonl",
            "workspace/pipeline_replay.py",
            "task/public_tests/cases.py",
        ]:
            file = self.out / target
            original = file.read_bytes()
            file.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "changed"):
                regrade(self.out)
            file.write_bytes(original)

    def test_different_behavior_does_not_satisfy_expect_fail(self):
        self.change(expected_difference={"path": "x", "expected": 1, "observed": 5})
        self.assertEqual(self.cli("--expect-fail"), 1)
        self.assertEqual(self.read()["status"], "reject")
        self.assertFalse(self.read()["expected_failure"])

    def test_missing_check_is_ungraded(self):
        (self.taskdir / "public_tests/pipeline_replay_public_check.py").unlink()
        self.assertEqual(self.cli("--expect-fail"), 2)
        self.assertFalse(self.read()["expected_failure"])
        self.assertEqual(self.read()["status"], "error")

    def test_missing_candidate_outputs_are_not_starter_rejections(self):
        self.assertEqual(
            self.cli("--expect-fail", "--command", "echo pass > pipeline_replay.py"), 2
        )
        self.assertEqual(self.read()["status"], "error")

    def test_failed_command_has_no_score(self):
        self.assertEqual(self.cli("--use-public-solution", "--command", "exit 9"), 2)
        self.assertEqual(self.read()["checks"], [])
        self.assertEqual(
            [e["returncode"] for e in self.read()["events"] if "returncode" in e], [9]
        )

    def test_timeout(self):
        self.assertEqual(self.cli("--command", "sleep 10", "--timeout", "1"), 2)
        self.assertIn("timeout", replay(self.out))

    def test_incomplete_even_with_exit_zero(self):
        self.change(public_checks=["true"])
        self.assertEqual(self.cli(), 2)

    def test_existing_output_preserved(self):
        self.out.mkdir(parents=True)
        (self.out / "user").write_text("keep")
        self.assertEqual(self.cli(), 2)
        self.assertEqual((self.out / "user").read_text(), "keep")
        with self.assertRaises(ValueError):
            execute_task(load_task(self.taskdir), self.taskdir / "run")

    def test_output_symlink(self):
        self.out.parent.mkdir()
        self.out.symlink_to(self.taskdir)
        self.assertEqual(self.cli(), 2)
        self.assertTrue(self.file.exists())

    def test_concurrent_new_sessions_keep_both(self):
        self.change(
            check_format="exit",
            public_checks=["true"],
            expected_failure=None,
            expected_difference=None,
        )
        task = load_task(self.taskdir)
        with ThreadPoolExecutor(2) as pool:
            results = list(
                pool.map(
                    lambda i: execute_task(task, self.out.parent / str(i)), range(2)
                )
            )
        self.assertTrue(
            all(r.passed and (r.session_dir / "log.json").exists() for r in results)
        )
        self.assertIn(
            (self.out.parent / "latest").resolve(), [r.session_dir for r in results]
        )

    def test_no_grader_path_or_ambient_secret_in_command_environment(self):
        from unittest.mock import patch

        self.change(
            check_format="exit",
            public_checks=["true"],
            expected_failure=None,
            expected_difference=None,
        )
        with patch.dict("os.environ", {"TEST_PRIVATE": "secret"}):
            self.assertEqual(
                self.cli("--command", 'test -z "$TEST_PRIVATE$VEYL_PUBLIC_TASK_ROOT"'),
                0,
            )

    def test_schema_guards(self):
        original = self.file.read_text()
        for kwargs in (
            {"public_checks": "true"},
            {"public_checks": [None]},
            {"public_checks": []},
            {"workspace": ".."},
            {"public_solution": "../file"},
            {"solution_target": "/tmp/file"},
            {"check_count": 0},
        ):
            with self.subTest(kwargs=kwargs):
                self.file.write_text(original)
                self.change(**kwargs)
                with self.assertRaises(ValueError):
                    load_task(self.taskdir)

    def test_check_protocol(self):
        for data in ([], [{}], [{"id": "x", "rule": "something", "difference": None}]):
            with self.assertRaises(ValueError):
                parse_report(json.dumps({"format": "foundry-v1", "checks": data}), 1)

    def test_renamed_target(self):
        self.change(
            solution_target="example.py",
            public_checks=['test -s "$FOUNDRY_WORKSPACE/example.py"'],
            check_format="exit",
            expected_failure=None,
            expected_difference=None,
        )
        self.assertEqual(self.cli("--use-public-solution"), 0)
        self.assertIn("pass", regrade(self.out))
