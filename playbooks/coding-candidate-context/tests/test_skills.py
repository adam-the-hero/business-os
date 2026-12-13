"""Contract tests for the candidate skills (change B).

check_skill is a pure checker over a skill folder. The positive tests run it on the real skills. Each negative
test builds a small valid skill, introduces one defect and expects exactly that defect to be reported.

Run from the candidate folder: python3 -I -B -m unittest discover -s tests
"""
from __future__ import annotations

import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG / "tools"))
import context_budget  # noqa: E402

PLAYBOOK = PKG.parent / "coding"
SKILLS = PKG / "SKILLS"
EXPECTED = {
    "playbook-route-new-soft", "playbook-route-existing-soft", "playbook-route-config-as-code",
    "playbook-freeze-and-verify", "playbook-resume", "playbook-release", "playbook-lessons", "playbook-project-launch",
}
ALLOWED_KEYS = {"name", "description", "allowed-tools", "disable-model-invocation"}
DESCRIPTION_LIMIT = 1536      # characters, description and when_to_use together (Claude Code documentation)
MAX_LINES = 150
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
STEP = re.compile(r"^(\d+)\. ")
PATH = re.compile(r"(?<![\w/.-])((?:[A-Za-z]+/)+[A-Za-z0-9_.-]+\.(?:md|json|py)|[A-Z][A-Z0-9_]+\.(?:md|json))(?![\w/-])")
SCRIPT_NAME = re.compile(r"\$\{CLAUDE_SKILL_DIR\}/scripts/([A-Za-z0-9_]+\.py)")
SCRIPT_CALL = re.compile(r'python3 -I "\$\{CLAUDE_SKILL_DIR\}/scripts/([A-Za-z0-9_]+\.py)" \S')
RULE = 'Bash(python3 -I "${CLAUDE_SKILL_DIR}/scripts/%s" *)'
PROJECT_SIDE = {"LESSONS.md", "CLAUDE.md", "AGENTS.md", "SKILL.md", "INSTALL.md"}


def referenced_paths(text: str) -> list:
    out = []
    for m in PATH.finditer(text):
        token = m.group(1)
        if token in PROJECT_SIDE or token.startswith("scripts/"):
            continue
        out.append(token)
    return out


def check_skill(folder: Path, playbook: Path = PLAYBOOK, pkg: Path = PKG) -> list:
    errs = []
    md = folder / "SKILL.md"
    if not md.is_file():
        return ["has no SKILL.md"]
    text = md.read_text(encoding="utf-8")
    try:
        meta = context_budget.parse_frontmatter(text)
    except context_budget.BudgetError as exc:
        return [f"frontmatter: {exc}"]
    extra = sorted(set(meta) - ALLOWED_KEYS)
    if extra:
        errs.append(f"unexpected frontmatter key {', '.join(extra)}")
    name = meta.get("name", "")
    if not NAME.match(name) or len(name) > 64:
        errs.append("name is not lowercase letters, digits and hyphens of at most 64 characters")
    if name != folder.name:
        errs.append(f"name {name!r} differs from folder {folder.name!r}")
    desc = meta.get("description", "")
    if not desc:
        errs.append("description is empty")
    if len(desc) > DESCRIPTION_LIMIT:
        errs.append(f"description has {len(desc)} characters, over {DESCRIPTION_LIMIT}")
    if desc and not desc.startswith("Use when"):
        errs.append("description does not start with 'Use when'")
    if "<" in desc or ">" in desc:
        errs.append("description contains an angle bracket")
    if "disable-model-invocation" in meta and meta["disable-model-invocation"] != "true":
        errs.append("disable-model-invocation must be true when present")
    lines = text.split("\n")
    if text.endswith("\n"):
        lines = lines[:-1]
    if len(lines) > MAX_LINES:
        errs.append(f"has {len(lines)} lines, over {MAX_LINES}")
    steps = [l for l in lines if STEP.match(l)]
    if not steps:
        errs.append("has no numbered steps")
    for expected, line in enumerate(steps, 1):
        if int(STEP.match(line).group(1)) != expected:
            errs.append(f"step numbering breaks at step {expected}")
            break
    for line in steps:
        if "Source: " not in line:
            errs.append(f"step {STEP.match(line).group(1)} names no source")
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    body = "\n".join(lines[end + 1:])
    tools = meta.get("allowed-tools", [])
    if not isinstance(tools, list):
        errs.append("allowed-tools must be a YAML list")
        tools = []
    used = set(SCRIPT_NAME.findall(body))
    called = set(SCRIPT_CALL.findall(body))
    for name in sorted(used):
        if not (folder / "scripts" / name).is_file():
            errs.append(f"refers to scripts/{name}, which does not exist")
        if RULE % name not in tools:
            errs.append(f"no allowed-tools rule for scripts/{name}")
        if name not in called:
            errs.append(f"calls scripts/{name} without an argument")
    for t in tools:
        if not any(t == RULE % n for n in used):
            errs.append(f"allowed-tools entry {t!r} matches no script the body calls")
    for token in referenced_paths(text):
        if not (playbook / token).exists() and not (pkg / token).exists() and not (folder / token).exists():
            errs.append(f"refers to {token}, which does not exist")
    return errs


VALID = """---
name: playbook-sample
description: Use when you need the sample procedure.
---

# Sample

1. Do the first thing. Source: START_HERE.md, First hour, step 1.
2. Do the second thing, see `OPERATIONS/DISK.md`. Source: OPERATIONS/DISK.md, last paragraph.
"""


class RealSkills(unittest.TestCase):
    def test_the_expected_skills_exist_and_nothing_else(self):
        self.assertEqual(EXPECTED, {p.name for p in SKILLS.iterdir() if p.is_dir()})

    def test_every_real_skill_passes_every_check(self):
        for folder in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
            with self.subTest(folder.name):
                self.assertEqual([], check_skill(folder))

    def test_only_the_launch_skill_is_person_started(self):
        for folder in SKILLS.iterdir():
            if folder.is_dir():
                meta = context_budget.parse_frontmatter((folder / "SKILL.md").read_text(encoding="utf-8"))
                self.assertEqual(folder.name == "playbook-project-launch", "disable-model-invocation" in meta, folder.name)

    def test_claude_md_points_only_at_skills_that_exist(self):
        text = (PKG / "TEMPLATES" / "CLAUDE.md").read_text(encoding="utf-8")
        named = set(re.findall(r"playbook-[a-z-]+[a-z]", text))
        self.assertTrue(named)
        self.assertEqual(set(), named - EXPECTED)
        self.assertEqual(EXPECTED, named)

    def test_scripts_are_where_the_skills_say_and_only_two_skills_have_them(self):
        have = {p.parent.parent.name: sorted(x.name for x in p.parent.iterdir()) for p in SKILLS.glob("*/scripts/*.py") if p.is_file()}
        self.assertEqual({"playbook-resume": ["resume_reconcile.py"], "playbook-freeze-and-verify": ["ci_poll.py", "test_digest.py"]}, have)

    def test_install_guide_exists_and_is_not_inside_a_skill_folder(self):
        self.assertTrue((SKILLS / "INSTALL.md").is_file())

    def test_every_step_cites_a_v611_file(self):
        for folder in SKILLS.iterdir():
            if folder.is_dir():
                for line in (folder / "SKILL.md").read_text(encoding="utf-8").splitlines():
                    if STEP.match(line):
                        cited = referenced_paths(line.split("Source: ", 1)[1])
                        self.assertTrue(cited, f"{folder.name}: no file in the source of {line[:50]!r}")


class NegativeControls(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="skills-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.folder = self.tmp / "playbook-sample"
        self.folder.mkdir()

    def make(self, text: str, folder: Path = None) -> list:
        folder = folder or self.folder
        folder.mkdir(exist_ok=True)
        (folder / "SKILL.md").write_text(text, encoding="utf-8")
        return check_skill(folder)

    def assertReported(self, text: str, needle: str, folder: Path = None):
        errs = self.make(text, folder)
        self.assertTrue(any(needle in e for e in errs), f"{needle!r} not in {errs}")

    def test_the_valid_sample_passes(self):
        self.assertEqual([], self.make(VALID))

    def test_no_skill_file(self):
        self.assertEqual(["has no SKILL.md"], check_skill(self.folder))

    def test_no_frontmatter(self):
        self.assertReported(VALID.split("---\n", 2)[2], "frontmatter")

    def test_unclosed_frontmatter(self):
        self.assertReported(VALID.replace("---\n\n# Sample", "\n# Sample"), "not closed")

    def test_name_differs_from_folder(self):
        self.assertReported(VALID.replace("name: playbook-sample", "name: playbook-other"), "differs from folder")

    def test_name_with_capitals_or_underscore(self):
        for bad in ("Playbook-Sample", "playbook_sample"):
            folder = self.tmp / bad
            self.assertReported(VALID.replace("name: playbook-sample", f"name: {bad}"), "lowercase", folder)

    def test_name_longer_than_64(self):
        long = "a" * 65
        self.assertReported(VALID.replace("name: playbook-sample", f"name: {long}"), "lowercase", self.tmp / long)

    def test_description_over_the_limit(self):
        self.assertReported(VALID.replace("the sample procedure.", "x" * DESCRIPTION_LIMIT), "over 1536")

    def test_description_exactly_at_the_limit_is_accepted(self):
        pad = DESCRIPTION_LIMIT - len("Use when ")
        self.assertEqual([], self.make(VALID.replace("Use when you need the sample procedure.", "Use when " + "x" * pad)))

    def test_description_empty(self):
        self.assertReported(VALID.replace("description: Use when you need the sample procedure.", "description:"), "empty")

    def test_description_does_not_start_with_use_when(self):
        self.assertReported(VALID.replace("Use when you", "This skill, if you"), "Use when")

    def test_description_with_angle_bracket(self):
        self.assertReported(VALID.replace("sample procedure", "sample <procedure>"), "angle bracket")

    def test_unexpected_frontmatter_key(self):
        self.assertReported(VALID.replace("---\n\n# Sample", "argument-hint: [x]\n---\n\n# Sample"), "unexpected frontmatter key")

    def test_duplicate_frontmatter_key(self):
        self.assertReported(VALID.replace("---\n\n# Sample", "name: playbook-sample\n---\n\n# Sample"), "frontmatter")

    def test_disable_flag_must_be_true(self):
        self.assertReported(VALID.replace("---\n\n# Sample", "disable-model-invocation: false\n---\n\n# Sample"), "must be true")

    def test_too_many_lines(self):
        body = "".join(f"{i}. step {i}. Source: START_HERE.md, x.\n" for i in range(3, 160))
        self.assertReported(VALID + body, "over 150")

    def test_exactly_150_lines_is_accepted(self):
        lines = VALID.splitlines()
        pad = MAX_LINES - len(lines)
        self.assertEqual([], self.make("\n".join(lines + [""] * pad) + "\n"))

    def test_step_without_source(self):
        self.assertReported(VALID.replace(" Source: START_HERE.md, First hour, step 1.", ""), "step 1 names no source")

    def test_numbering_breaks(self):
        self.assertReported(VALID.replace("2. Do the second", "3. Do the second"), "numbering breaks")

    def test_no_numbered_steps(self):
        self.assertReported(VALID.split("1. Do")[0], "no numbered steps")

    def test_source_file_missing(self):
        self.assertReported(VALID.replace("OPERATIONS/DISK.md, last", "OPERATIONS/NO_SUCH_FILE.md, last"), "NO_SUCH_FILE.md")

    def test_backticked_file_missing(self):
        self.assertReported(VALID.replace("`OPERATIONS/DISK.md`", "`TEMPLATES/NOT_THERE.md`"), "NOT_THERE.md")

    CALL = '3. Run `python3 -I "${CLAUDE_SKILL_DIR}/scripts/tool.py" --repo .` now. Source: START_HERE.md, First hour, step 1.\n'
    RULE_LINE = 'allowed-tools:\n  - Bash(python3 -I "${CLAUDE_SKILL_DIR}/scripts/tool.py" *)\n'

    def with_script(self, body=CALL, tools=RULE_LINE, script=True):
        if script:
            (self.folder / "scripts").mkdir(parents=True, exist_ok=True)
            (self.folder / "scripts" / "tool.py").write_text("print(1)\n")
        return VALID.replace("---\n\n# Sample", tools + "---\n\n# Sample") + body

    def test_a_script_with_its_rule_passes(self):
        self.assertEqual([], self.make(self.with_script()))

    def test_script_without_an_allowed_tools_rule(self):
        self.assertReported(self.with_script(tools=""), "no allowed-tools rule")

    def test_rule_for_a_script_the_body_never_calls(self):
        self.assertReported(self.with_script(body=""), "matches no script")

    def test_a_script_that_does_not_exist(self):
        self.assertReported(self.with_script(script=False), "does not exist")

    def test_a_script_called_without_an_argument(self):
        self.assertReported(self.with_script(body=self.CALL.replace(' --repo .', '')), "without an argument")

    def test_allowed_tools_as_a_plain_string(self):
        self.assertReported(self.with_script(tools='allowed-tools: Bash(python3 -I "${CLAUDE_SKILL_DIR}/scripts/tool.py" *)\n'), "YAML list")

    def test_a_broader_rule_than_the_script_is_refused(self):
        self.assertReported(self.with_script(tools='allowed-tools:\n  - Bash(python3 *)\n'), "matches no script")

    def test_a_file_that_exists_only_in_the_candidate_is_accepted(self):
        self.assertEqual([], self.make(VALID.replace("`OPERATIONS/DISK.md`", "`SKILLS/INSTALL.md`")))


if __name__ == "__main__":
    unittest.main()
