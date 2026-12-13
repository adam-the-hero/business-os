"""Contract tests for the candidate TEMPLATES/CLAUDE.md (change A).

The checker is a pure function over text. Each negative test feeds it the real file with one defect
introduced and expects exactly that defect to be reported, so a checker that passes everything fails here.

Run from the candidate folder: python3 -I -B -m unittest discover -s tests
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
CLAUDE_MD = PKG / "TEMPLATES" / "CLAUDE.md"
README = PKG / "README.md"
CORE_RULES = PKG.parent / "coding" / "CORE_RULES.md"

MAX_LINES = 60
MIN_RULES, MAX_RULES = 8, 10
MAX_RULE_LINES = 2
SHOUTING = re.compile(r"\b(?:MUST|NEVER|ALWAYS|IMPORTANT|CRITICAL|WARNING|DO NOT)\b")
READ_AGENTS = re.compile(r"(?i)\b(?:read|open|load|see|consult)\b[^\n]*AGENTS\.md")
IMPORT_LINE = "@AGENTS.md"

# One phrase per obligation that the template restates. If a rule is shortened away, its phrase goes with it.
OBLIGATIONS = {
    "authority (core 2)": "Never self-authorise",
    "roles (core 3)": "normally does not code",
    "tiers (core 5)": "splitting commits never lowers a tier",
    "evidence (core 6)": "exact SHA and tree",
    "exit codes (convention 7)": "Never hide an exit code",
    "states (core 7)": "paused and blocked are not verified",
    "release (core 10)": "protected pipeline",
    "critical DA finding (core 10)": "critical DA finding",
    "credentials (core 11)": "not sandboxes",
    "cost (core 13)": "Missing billing data is not zero spend",
    "disk (core 9)": "heavy_run.py",
    "security (core 14)": "cannot pass",
}
COMPACT_KEEP = ("task card ID", "frozen SHA", "open findings", "exit codes", "next safe action")


def rule_blocks(text: str) -> list[list[str]]:
    """Numbered rules under 'Rules for every turn', each with its continuation lines."""
    lines = text.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == "## Rules for every turn")
    except StopIteration:
        return []
    blocks: list[list[str]] = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("# "):
            break
        if re.match(r"\d+\. ", line):
            blocks.append([line])
        elif line.startswith("   ") and blocks:
            blocks[-1].append(line)
    return blocks


def check_claude_md(text: str) -> list[str]:
    errs: list[str] = []
    lines = text.splitlines()
    if lines.count(IMPORT_LINE) != 1:
        errs.append("needs exactly one line '@AGENTS.md' on its own")
    other_imports = [l for l in lines if l.strip().startswith("@") and l.strip() != IMPORT_LINE]
    if other_imports:
        errs.append("has an import other than AGENTS.md")
    if len(lines) > MAX_LINES:
        errs.append(f"has {len(lines)} lines, over the limit of {MAX_LINES}")
    if "**" in text:
        errs.append("contains bold markers")
    if SHOUTING.search(text):
        errs.append("contains a shouting word")
    if any(READ_AGENTS.search(l) for l in lines if l.strip() != IMPORT_LINE):
        errs.append("tells the agent to read AGENTS.md instead of importing it")
    blocks = rule_blocks(text)
    if not MIN_RULES <= len(blocks) <= MAX_RULES:
        errs.append(f"has {len(blocks)} numbered rules, wanted {MIN_RULES} to {MAX_RULES}")
    for b in blocks:
        if len(b) > MAX_RULE_LINES:
            errs.append(f"rule starting '{b[0][:30]}' has {len(b)} lines, over {MAX_RULE_LINES}")
    for name, phrase in OBLIGATIONS.items():
        if phrase not in text:
            errs.append(f"lost its statement of {name}")
    if "# Compact instructions" not in lines:
        errs.append("has no 'Compact instructions' heading")
    else:
        body = text.split("# Compact instructions", 1)[1].split("\n## ", 1)[0]
        for need in COMPACT_KEEP:
            if need not in body:
                errs.append(f"Compact instructions do not name: {need}")
    if "[Project name]" not in text or "[installed playbook path]" not in text:
        errs.append("lost its project placeholders")
    return errs


def mapping_numbers(readme: str) -> list[int]:
    """Rule numbers in the first column of the 'Where each core rule lives' table."""
    try:
        section = readme.split("### Where each core rule lives", 1)[1].split("\n### ", 1)[0]
    except IndexError:
        return []
    return [int(m.group(1)) for m in re.finditer(r"^\| (\d+) \|", section, re.M)]


def check_mapping(readme: str) -> list[str]:
    nums = mapping_numbers(readme)
    errs = [f"mapping table lacks core rule {n}" for n in range(1, 17) if n not in nums]
    errs += [f"mapping table lists core rule {n} twice" for n in sorted(set(nums)) if nums.count(n) > 1]
    errs += [f"mapping table lists core rule {n}, which does not exist" for n in sorted(set(nums)) if not 1 <= n <= 16]
    return errs


class RealFile(unittest.TestCase):
    def setUp(self):
        self.text = CLAUDE_MD.read_text(encoding="utf-8")

    def test_template_passes_every_check(self):
        self.assertEqual([], check_claude_md(self.text))

    def test_import_line_is_present_once(self):
        self.assertEqual(1, self.text.splitlines().count("@AGENTS.md"))

    def test_line_limit(self):
        self.assertLessEqual(len(self.text.splitlines()), MAX_LINES)

    def test_readme_maps_all_sixteen_core_rules(self):
        self.assertEqual([], check_mapping(README.read_text(encoding="utf-8")))

    def test_core_rules_file_still_has_sixteen_rules(self):
        # The mapping table is only meaningful while the released file has these 16 rules.
        core = CORE_RULES.read_text(encoding="utf-8")
        self.assertEqual(list(range(1, 17)), [int(m.group(1)) for m in re.finditer(r"^(\d+)\. ", core, re.M)])

    def test_readme_carries_the_candidate_banner(self):
        self.assertIn("**Candidate: not released, not certified.**", README.read_text(encoding="utf-8"))


class NegativeControls(unittest.TestCase):
    def setUp(self):
        self.text = CLAUDE_MD.read_text(encoding="utf-8")

    def assertReported(self, text: str, needle: str):
        errs = check_claude_md(text)
        self.assertTrue(any(needle in e for e in errs), f"{needle!r} not reported in {errs}")

    def test_missing_import(self):
        self.assertReported(self.text.replace("@AGENTS.md\n", ""), "exactly one line")

    def test_import_not_on_its_own_line(self):
        self.assertReported(self.text.replace("@AGENTS.md\n", "See @AGENTS.md here\n"), "exactly one line")

    def test_second_import(self):
        self.assertReported(self.text.replace("@AGENTS.md\n", "@AGENTS.md\n@CORE_RULES.md\n"), "import other than")

    def test_too_many_lines(self):
        self.assertReported(self.text + "\n" * 40 + "extra line\n", "over the limit")

    def test_bold_marker(self):
        self.assertReported(self.text.replace("Authority:", "**Authority:**", 1), "bold")

    def test_shouting_word(self):
        self.assertReported(self.text.replace("Never self-authorise", "NEVER self-authorise", 1), "shouting")

    def test_read_instruction(self):
        self.assertReported(self.text.replace("# [Project name] - Claude Code entrypoint\n", "# P\n\nRead `AGENTS.md` first.\n", 1),
                            "instead of importing")

    def test_rule_of_three_lines(self):
        longer = self.text.replace("   Never bypass a critical DA finding.\n", "   Never bypass a critical DA finding.\n   One line too many.\n", 1)
        self.assertReported(longer, "lines, over 2")

    def test_too_few_rules(self):
        text = self.text
        for n in (10, 9, 8):
            text = re.sub(rf"^{n}\. .*\n", "", text, flags=re.M)
        self.assertReported(text, "numbered rules")

    def test_each_obligation_is_enforced(self):
        for name, phrase in OBLIGATIONS.items():
            with self.subTest(name):
                self.assertReported(self.text.replace(phrase, "removed", 1), name)

    def test_compact_instructions_missing(self):
        self.assertReported(self.text.replace("# Compact instructions", "# Notes"), "Compact instructions")

    def test_compact_instructions_each_item_is_checked(self):
        for need in COMPACT_KEEP:
            with self.subTest(need):
                head, tail = self.text.split("# Compact instructions", 1)
                self.assertReported(head + "# Compact instructions" + tail.replace(need, "something", 1), need)

    def test_mapping_missing_a_rule(self):
        readme = README.read_text(encoding="utf-8")
        for n in (1, 8, 16):
            with self.subTest(n):
                cut = re.sub(rf"^\| {n} \|.*\n", "", readme, flags=re.M)
                self.assertTrue(any(f"lacks core rule {n}" in e for e in check_mapping(cut)))

    def test_mapping_duplicate_and_unknown_rule(self):
        readme = README.read_text(encoding="utf-8")
        dup = readme.replace("| 2 | Authority |", "| 1 | Authority |", 1)
        self.assertTrue(any("twice" in e for e in check_mapping(dup)))
        extra = readme.replace("| 16 | Lessons learnt |", "| 17 | Lessons learnt |", 1)
        self.assertTrue(any("does not exist" in e for e in check_mapping(extra)))

    def test_no_mapping_section_at_all(self):
        self.assertEqual(16, len(check_mapping("# Nothing here\n")))


if __name__ == "__main__":
    unittest.main()
