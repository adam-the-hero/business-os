"""Tests for tools/context_budget.py (change B). Synthetic playbooks give exact numbers; the real run is checked too."""
from __future__ import annotations

import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG / "tools"))
import context_budget  # noqa: E402

SKILL = "---\nname: {n}\ndescription: Use when {d}.\n---\n1. step. Source: START_HERE.md.\n"


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="budget-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.pb, self.cand = self.tmp / "pb", self.tmp / "cand"
        sizes = {"START_HERE.md": 10, "CORE_RULES.md": 20, "PLAYBOOK.md": 100, "TEMPLATES/CLAUDE.md": 7,
                 "TEMPLATES/AGENTS.md": 5, "AGENTS/lead.md": 3, "ROUTES/NEW_SOFT.md": 4, "ROUTES/EXISTING_SOFT.md": 40,
                 "ROUTES/CONFIG_AS_CODE.md": 400}
        for rel, n in sizes.items():
            self.write(self.pb / rel, "x" * n)
        self.write(self.cand / "TEMPLATES" / "CLAUDE.md", "y" * 6)
        self.write(self.cand / "SKILLS" / "one" / "SKILL.md", SKILL.format(n="one", d="a"))
        self.write(self.cand / "SKILLS" / "two" / "SKILL.md", SKILL.format(n="two", d="bb"))

    @staticmethod
    def write(path: Path, text: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = context_budget.main(["--playbook", str(self.pb), "--candidate", str(self.cand), *args])
        return rc, out.getvalue(), err.getvalue()

    def test_exact_before_and_after(self):
        r = context_budget.budget(self.pb, self.cand, "NEW_SOFT")
        self.assertEqual(10 + 20 + 100 + 7 + 5 + 3 + 4, r["before_bytes"])
        entry = len("one: Use when a.\n") + len("two: Use when bb.\n")
        self.assertEqual(6 + 5 + entry, r["after_bytes"])
        self.assertEqual(2, r["skills_counted"])

    def test_route_changes_only_the_route_file(self):
        base = context_budget.budget(self.pb, self.cand, "NEW_SOFT")["before_bytes"]
        self.assertEqual(base - 4 + 40, context_budget.budget(self.pb, self.cand, "EXISTING_SOFT")["before_bytes"])
        self.assertEqual(base - 4 + 400, context_budget.budget(self.pb, self.cand, "CONFIG_AS_CODE")["before_bytes"])

    def test_result_is_labelled_static_and_self_attested(self):
        r = context_budget.budget(self.pb, self.cand, "NEW_SOFT")
        self.assertIs(r["self_attested_only"], True)
        self.assertIn("not token use", r["kind"])

    def test_json_output_parses(self):
        rc, out, _ = self.run_main("--json")
        self.assertEqual(0, rc)
        self.assertEqual("NEW_SOFT", json.loads(out)["route"])

    def test_text_output_says_it_is_not_token_use(self):
        rc, out, _ = self.run_main()
        self.assertEqual(0, rc)
        self.assertIn("not token use", out)

    def test_multibyte_text_is_counted_in_bytes(self):
        self.write(self.cand / "SKILLS" / "one" / "SKILL.md", SKILL.format(n="one", d="é"))
        entry = len("one: Use when é.\n".encode("utf-8")) + len("two: Use when bb.\n")
        self.assertEqual(6 + 5 + entry, context_budget.budget(self.pb, self.cand, "NEW_SOFT")["after_bytes"])

    # negative controls: an unknown reading is an error, never zero
    def test_missing_playbook_file_is_an_error(self):
        (self.pb / "CORE_RULES.md").unlink()
        rc, out, err = self.run_main()
        self.assertEqual((2, ""), (rc, out))
        self.assertIn("CORE_RULES.md", err)

    def test_missing_route_file_is_an_error(self):
        (self.pb / "ROUTES" / "NEW_SOFT.md").unlink()
        self.assertEqual(2, self.run_main()[0])

    def test_unknown_route_is_an_error(self):
        self.assertEqual(2, self.run_main("--route", "OTHER")[0])

    def test_missing_candidate_claude_md_is_an_error(self):
        (self.cand / "TEMPLATES" / "CLAUDE.md").unlink()
        self.assertEqual(2, self.run_main()[0])

    def test_no_skills_is_an_error(self):
        shutil.rmtree(self.cand / "SKILLS")
        self.assertEqual(2, self.run_main()[0])

    def test_skill_without_file_is_an_error(self):
        (self.cand / "SKILLS" / "one" / "SKILL.md").unlink()
        self.assertEqual(2, self.run_main()[0])

    def test_skill_with_broken_frontmatter_is_an_error(self):
        self.write(self.cand / "SKILLS" / "one" / "SKILL.md", "no frontmatter here\n")
        self.assertEqual(2, self.run_main()[0])

    def test_skill_without_description_is_an_error(self):
        self.write(self.cand / "SKILLS" / "one" / "SKILL.md", "---\nname: one\n---\nbody\n")
        self.assertEqual(2, self.run_main()[0])


class RealRun(unittest.TestCase):
    def test_after_is_smaller_than_before_for_every_route(self):
        for route in context_budget.ROUTES:
            r = context_budget.budget(PKG.parent / "coding", PKG, route)
            self.assertGreater(r["before_bytes"], r["after_bytes"], route)

    def test_readme_states_the_current_numbers(self):
        readme = (PKG / "README.md").read_text(encoding="utf-8")
        for route in context_budget.ROUTES:
            r = context_budget.budget(PKG.parent / "coding", PKG, route)
            row = re.search(rf"^\| {route} \| (\d+) \| (\d+) \|", readme, re.M)
            self.assertIsNotNone(row, f"README has no size row for {route}")
            self.assertEqual((str(r["before_bytes"]), str(r["after_bytes"])), row.groups(), route)

    def test_readme_does_not_call_the_numbers_savings(self):
        readme = (PKG / "README.md").read_text(encoding="utf-8")
        section = readme.split("### Static size of the start reading", 1)[1].split("\n## ", 1)[0].lower()
        self.assertIn("not token use", section)
        self.assertNotRegex(section, r"saves? (?:tokens|cost)|cheaper|reduces? (?:token|cost)")


if __name__ == "__main__":
    unittest.main()
