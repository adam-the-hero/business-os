"""Checks for OPERATIONS/CONTEXT_BUDGET.md (change D): length, required topics, no promised savings, no dashes."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
DOC = PKG / "OPERATIONS" / "CONTEXT_BUDGET.md"
MAX_LINES = 80
TOPICS = {
    "code intelligence": r"(?i)code intelligence plugin \(LSP\)",
    "language server needs": r"(?i)language server binary",
    "subagent": r"(?i)subagent",
    "/usage": r"/usage",
    "permissions.deny": r"permissions\.deny",
    "Read deny rule": r"Read\(\./",
    "docs pointer": r"(?i)docs:",
    "evidence level": r"SPECIFIED",
}
PROMISES = re.compile(r"(?i)\b(?:saves?|saving|savings|cheaper|reduces? (?:token|cost|context)|cuts? (?:token|cost)|faster)\b|\d+\s?%|\d+x\b")
DASHES = re.compile("[–—]")


def check(text: str) -> list:
    errs = []
    if len(text.splitlines()) > MAX_LINES:
        errs.append(f"has {len(text.splitlines())} lines, over {MAX_LINES}")
    for name, pattern in TOPICS.items():
        if not re.search(pattern, text):
            errs.append(f"lacks the topic {name}")
    # the one sentence that says what the file does not do is allowed to use the word saving
    scan = text.replace("It promises no saving and nothing here was measured", "")
    if PROMISES.search(scan):
        errs.append("promises a saving or a speed")
    if DASHES.search(text):
        errs.append("contains an en or em dash")
    if not text.lstrip().startswith("# Context budget"):
        errs.append("has the wrong title")
    return errs


class Doc(unittest.TestCase):
    def setUp(self):
        self.text = DOC.read_text(encoding="utf-8")

    def test_the_real_file_passes(self):
        self.assertEqual([], check(self.text))

    def assertReported(self, text, needle):
        errs = check(text)
        self.assertTrue(any(needle in e for e in errs), f"{needle!r} not in {errs}")

    def test_too_long(self):
        self.assertReported(self.text + "line\n" * 60, "over 80")

    def test_exactly_the_limit_is_accepted(self):
        lines = self.text.splitlines()
        padded = "\n".join(lines + [""] * (MAX_LINES - len(lines))) + "\n"
        self.assertEqual(MAX_LINES, len(padded.splitlines()))
        self.assertEqual([], check(padded))

    def test_each_topic_is_required(self):
        for name, pattern in TOPICS.items():
            with self.subTest(name):
                stripped = re.sub(pattern, "removed", self.text)
                self.assertReported(stripped, name)

    def test_promised_savings_are_rejected(self):
        for claim in ("This saves tokens.", "It is cheaper.", "It reduces token use.", "A 40% cut.", "Runs 3x better.", "It is faster."):
            with self.subTest(claim):
                self.assertReported(self.text + "\n" + claim + "\n", "promises")

    def test_dashes_are_rejected(self):
        self.assertReported(self.text + "\nA pause — here.\n", "dash")
        self.assertReported(self.text + "\nRange 1–2.\n", "dash")

    def test_title(self):
        self.assertReported(self.text.replace("# Context budget", "# Notes", 1), "title")


if __name__ == "__main__":
    unittest.main()
