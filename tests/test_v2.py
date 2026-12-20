import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class V2Test(unittest.TestCase):
    def test_rules_budget(self):
        old = (ROOT / "evals/arms/unicorntail-v1.md").read_bytes()
        self.assertLess(len((ROOT / "rules.md").read_bytes()), len(old) * .8)

    def test_routing(self):
        sys.path.insert(0, str(ROOT / "bin"))
        from compare import route_score
        answers = [label for _, label in json.loads((ROOT / "evals/v2/routing.json").read_text())]
        self.assertEqual(route_score(json.dumps(answers)), 12)
        self.assertEqual(route_score(json.dumps(answers[:-1])), 0)
        self.assertEqual(route_score("invalid"), 0)

    def test_candidate_only_plan(self):
        plan = subprocess.check_output([sys.executable, ROOT / "bin/compare.py",
                                        "--candidate-only", "codex:sample"], text=True)
        jobs = json.loads(plan)
        self.assertEqual(len(jobs), 4)
        self.assertEqual({j["arm"] for j in jobs}, {"v2"})

    def test_plan(self):
        plan = subprocess.check_output([sys.executable, ROOT / "bin/compare.py",
                                        "codex:model-a", "claude:model-b"], text=True)
        jobs = json.loads(plan)
        self.assertEqual(len(jobs), 16)
        for model in ("codex:model-a", "claude:model-b"):
            for arm in ("v1", "v2"):
                cases = {c for j in jobs if j["model"] == model and j["arm"] == arm for c in j["cases"]}
                self.assertEqual(len(cases), 15)


class ReportTest(unittest.TestCase):
    def test_counts_paired_changes(self):
        sys.path.insert(0, str(ROOT / "bin"))
        from summarize import summarize
        rows = [
            dict(model="m", case=case, arm=arm, passed=passed)
            for case, before, after in [("a", 0, 1), ("b", 1, 0), ("c", 1, 1)]
            for arm, passed in [("v1", before), ("v2", after)]
        ]
        result = summarize(rows)
        self.assertEqual(result["wins"], 1)
        self.assertEqual(result["losses"], 1)
        self.assertEqual(result["v1"], dict(passed=2))
        with self.assertRaises(ValueError):
            summarize(rows[:-1])
        with self.assertRaises(ValueError):
            summarize(rows + rows[:1])

    def test_batch_scores(self):
        sys.path.insert(0, str(ROOT / "bin"))
        from summarize import expand
        sample = dict(model="codex:model", arm="v1", batch="added", cases=["a","b"],
                      answer='{"a":"one","b":"two"}', usage=dict(input_tokens=11, output_tokens=7))
        self.assertEqual([r["answer"] for r in expand(sample)], ["one", "two"])
        with self.assertRaises(ValueError):
            expand(dict(sample, answer='{"a":"missing second answer"}'))

    def test_claude_adapter(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / "bin"))
        from compare import call
        with patch("subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, json.dumps(
                dict(result="ok", usage=dict(input_tokens=9, output_tokens=1))))
            answer, usage = call("claude:sonnet", "Example")
            self.assertEqual(answer, "ok")
            self.assertEqual(usage["output_tokens"], 1)
            self.assertIn("sonnet", run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs["input"], "Example")
