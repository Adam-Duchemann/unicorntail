import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SkillTest(unittest.TestCase):
    def test_minimal_skill_package(self):
        manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        self.assertEqual(manifest["name"], "unicorntail")
        self.assertEqual(manifest["version"].split(".")[0], "2")
        for location in manifest["skills"]:
            folder = ROOT / location
            skill = (folder / "SKILL.md").read_text()
            for name in ("rules.md", "routing.md"):
                self.assertIn(f"]({name})", skill)
                self.assertEqual((folder / name).read_bytes(), (ROOT / name).read_bytes())
