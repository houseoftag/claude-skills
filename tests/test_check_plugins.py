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

    def test_dangling_backtick_reference(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, GOOD, ["reference/b.md"])
            errs = cp.check_skill(s)
            self.assertEqual(len(errs), 1)
            self.assertIn("reference/a.md", errs[0])

    def test_code_fences_skipped_and_line_numbers_kept(self):
        body = GOOD + "```md\nSee `reference/c.md` and [d](reference/d.md).\n```\n[e](reference/e.md)\n"
        with tempfile.TemporaryDirectory() as t:
            s = make(t, body, ["reference/a.md", "reference/b.md"])
            errs = cp.check_skill(s)
            self.assertEqual(len(errs), 1)
            self.assertIn("`reference/e.md` (line 9)", errs[0])

    def test_inline_triple_backtick_does_not_hide_later_links(self):
        body = GOOD + "Use ``` to open a fence.\n\n[e](reference/e.md)\n\n```\ncode\n```\n"
        with tempfile.TemporaryDirectory() as t:
            s = make(t, body, ["reference/a.md", "reference/b.md"])
            errs = cp.check_skill(s)
            self.assertEqual(len(errs), 1)
            self.assertIn("`reference/e.md` (line 8)", errs[0])

    def test_urls_and_anchors_are_not_file_references(self):
        body = GOOD + "[u](https://example.com/x.md) [m](mailto:a@example.com) [s](#top) [a](reference/a.md#top)\n"
        with tempfile.TemporaryDirectory() as t:
            s = make(t, body, ["reference/a.md", "reference/b.md"])
            self.assertEqual(cp.check_skill(s), [])

    def test_missing_name(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, "---\ndescription: A demo\n---\nbody\n")
            self.assertTrue(any("`name`" in e for e in cp.check_skill(s)))

    def test_no_frontmatter(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, "# Demo\n\nbody\n")
            self.assertTrue(any("no frontmatter" in e for e in cp.check_skill(s)))

    def test_multiline_descriptions_pass(self):
        for desc in ("description: >\n  Use when x.\n  Also y.", "description: |-\n  Use when x.",
                     "description:\n  Use when x.\n  Also y.", 'description: "Use when: x"'):
            with tempfile.TemporaryDirectory() as t:
                s = make(t, f"---\nname: demo\n{desc}\n---\nbody\n")
                self.assertEqual(cp.check_skill(s), [], desc)

    def test_empty_descriptions_fail(self):
        for desc in ("description:", "description: >", "description: >-\n", 'description: ""', "description: ''"):
            with tempfile.TemporaryDirectory() as t:
                s = make(t, f"---\nname: demo\n{desc}\n---\nbody\n")
                self.assertTrue(any("`description`" in e for e in cp.check_skill(s)), desc)

    def test_empty_description_with_trailing_comment_fails(self):
        for desc in ("description: > # note", "description: # x", "description: |- # n", 'description: "" # x'):
            with tempfile.TemporaryDirectory() as t:
                s = make(t, f"---\nname: demo\n{desc}\n---\nbody\n")
                self.assertTrue(any("`description`" in e for e in cp.check_skill(s)), desc)

    def test_description_with_comment_after_body_passes(self):
        for desc in ("description: >  # note\n  Use when x.", 'description: "Use # here" # c'):
            with tempfile.TemporaryDirectory() as t:
                s = make(t, f"---\nname: demo\n{desc}\n---\nbody\n")
                self.assertEqual(cp.check_skill(s), [], desc)

    def test_explicit_relative_paths_checked(self):
        body = GOOD + "See `./reference/missing.md` and `../up.md`.\n"
        with tempfile.TemporaryDirectory() as t:
            s = make(t, body, ["reference/a.md", "reference/b.md"])
            errs = cp.check_skill(s)
            self.assertEqual(len(errs), 2, errs)
            self.assertIn("./reference/missing.md", errs[0])

    def test_explicit_relative_path_that_exists_passes(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, GOOD + "See `./reference/a.md`.\n", ["reference/a.md", "reference/b.md"])
            self.assertEqual(cp.check_skill(s), [])

    def test_bare_local_file_name_checked(self):
        body = GOOD + "Copy `template.sh` and `tempate.sh`; run `npm test`, see `package.json`.\n"
        with tempfile.TemporaryDirectory() as t:
            s = make(t, body, ["reference/a.md", "reference/b.md", "template.sh"])
            errs = cp.check_skill(s)
            self.assertEqual(len(errs), 1, errs)
            self.assertIn("`tempate.sh`", errs[0])

    def test_bare_name_ignored_when_skill_ships_no_such_file_type(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, GOOD + "Edit `package.json` or `CONTEXT.md`.\n", ["reference/a.md", "reference/b.md"])
            self.assertEqual(cp.check_skill(s), [])

    def test_markdown_link_does_not_fall_back_to_plugin_root(self):
        with tempfile.TemporaryDirectory() as t:
            s = make(t, GOOD + "[README](README.md)\n", ["reference/a.md", "reference/b.md"])
            (s.parents[2] / "README.md").write_text("x")  # plugin root, not the skill dir
            errs = cp.check_skill(s)
            self.assertEqual(len(errs), 1, errs)
            self.assertIn("README.md", errs[0])

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            make(t, GOOD, ["reference/a.md"])
            self.assertEqual(cp.main(["x", t]), 1)
        with tempfile.TemporaryDirectory() as t:
            make(t, GOOD, ["reference/a.md", "reference/b.md"])
            self.assertEqual(cp.main(["x", t]), 0)


if __name__ == "__main__":
    unittest.main()
