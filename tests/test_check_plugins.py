import importlib.util
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "check_plugins", Path(__file__).resolve().parent.parent / "scripts" / "check-plugins.py")
cp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cp)


def make(root, body, files=()):
    d = Path(root) / "plugins" / "demo" / "skills" / "demo"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(body)
    for f in files:
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text("x")
    return d / "SKILL.md"


GOOD = "---\nname: demo\ndescription: A demo\n---\nSee `reference/a.md` and [b](reference/b.md).\n"


class CheckPlugins(unittest.TestCase):
    def test_good_skill(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, GOOD, ["reference/a.md", "reference/b.md"])
            self.assertEqual(cp.check_skill(s), [])

    def test_dangling_reference(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, GOOD, ["reference/a.md"])
            errs = cp.check_skill(s)
            self.assertEqual(len(errs), 1)
            self.assertIn("reference/b.md", errs[0])

    def test_missing_description(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, "---\nname: demo\n---\nbody\n")
            self.assertTrue(any("description" in e for e in cp.check_skill(s)))

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            make(t, GOOD, ["reference/a.md"])
            self.assertEqual(cp.main(["x", t]), 1)
        with tempfile.TemporaryDirectory() as t:
            make(t, GOOD, ["reference/a.md", "reference/b.md"])
            self.assertEqual(cp.main(["x", t]), 0)


if __name__ == "__main__":
    unittest.main()
