import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class RunnerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.repo = self.home / "fresh clone"
        src = Path(__file__).resolve().parents[1]
        shutil.copytree(src / "bin", self.repo / "bin")
        shutil.copytree(src / "evals/modal", self.repo / "evals/modal")
        (self.repo / "rules.md").write_text("local rules")
        self.calls = self.home / "calls"
        stub = self.home / "claude"
        stub.write_text("""#!/bin/sh
echo call >> "$HOME/calls"
case "$*" in
  *"You are grading"*) echo '{"pass":true,"reason":"ok"}' ; exit "${JUDGE_STATUS:-0}" ;;
  *) echo "$*"; exit "${SUBJECT_STATUS:-0}" ;;
esac
""")
        stub.chmod(0o755)

    def invoke(self, *args, **env):
        return subprocess.run([self.repo / "bin/run-evals.sh", *args],
                              cwd=self.home, text=True, capture_output=True,
                              env=dict(HOME=str(self.home), PATH=f"{self.home}:/usr/bin:/bin", **env))

    def test_preview(self):
        result = self.invoke("--dry-run", "both", "3", "modal")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("12 paid model calls", result.stdout)
        self.assertFalse(self.calls.exists())
        self.assertFalse((self.repo / "evals/results").exists())

    def test_arms(self):
        result = self.invoke("both", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.calls.read_text().splitlines()), 4)
        out, = (self.repo / "evals/results").iterdir()
        for arm in ("with", "without"):
            answer = (out / f"modal.{arm}.1.answer.md").read_text()
            self.assertEqual("local rules" in answer, arm == "with")

    def test_partial_answer_is_never_graded(self):
        result = self.invoke("without", "1", "modal", SUBJECT_STATUS="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls.read_text(), "call\n")

    def test_failed_judge_cannot_pass(self):
        result = self.invoke("with", "1", "modal", JUDGE_STATUS="1")
        self.assertNotEqual(result.returncode, 0)
        report, = (self.repo / "evals/results").glob("*/results.tsv")
        self.assertIn("judge_error", report.read_text())

    def test_invalid_requests_are_free(self):
        for args in [(), ("both", "0"), ("with", "1", "missing")]:
            self.assertNotEqual(self.invoke(*args).returncode, 0)
        self.assertFalse(self.calls.exists())
