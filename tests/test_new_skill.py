import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class NewSkillScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "scripts").mkdir()
        shutil.copy(REPO / "scripts" / "new-skill.sh", self.tmp / "scripts")
        (self.tmp / ".claude-plugin").mkdir()
        shutil.copy(
            REPO / ".claude-plugin" / "marketplace.json", self.tmp / ".claude-plugin"
        )
        (self.tmp / "plugins").mkdir()

    def run_script(self, name, description, env=None):
        return subprocess.run(
            ["bash", str(self.tmp / "scripts" / "new-skill.sh"), name, description],
            capture_output=True,
            text=True,
            env=env,
        )

    def assert_scaffold(self, name, description):
        result = self.run_script(name, description)
        self.assertEqual(result.returncode, 0, result.stderr)
        plugin = json.loads(
            (self.tmp / "plugins" / name / ".claude-plugin" / "plugin.json").read_text()
        )
        self.assertEqual(plugin["description"], description)
        market = json.loads(
            (self.tmp / ".claude-plugin" / "marketplace.json").read_text()
        )
        entries = [p for p in market["plugins"] if p["name"] == name]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["description"], description)

    def test_apostrophe_in_description(self):
        self.assert_scaffold("demo", "Tag's demo skill")

    def test_double_quotes_in_description(self):
        self.assert_scaffold("demo2", 'Say "hi" skill')

    def test_plain_description(self):
        self.assert_scaffold("demo3", "A plain skill")

    def test_invalid_name_creates_nothing(self):
        result = self.run_script("Bad Name/../x", "desc")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list((self.tmp / "plugins").iterdir()), [])

    def test_names_outside_the_pattern_are_refused(self):
        # A UTF-8 locale is the case that matters: there the ranges a-z and 0-9
        # match more than ASCII. If the machine lacks en_US.UTF-8, bash falls
        # back to the C locale and the non-ASCII names are refused either way.
        env = dict(os.environ, LC_ALL="en_US.UTF-8")
        for name in ["Bad", "a_b", "a.b", "caf\u00e9", "\u00df", "\uff41", "\u00b2", "\u0663"]:
            with self.subTest(name=name):
                result = self.run_script(name, "desc", env=env)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(list((self.tmp / "plugins").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
