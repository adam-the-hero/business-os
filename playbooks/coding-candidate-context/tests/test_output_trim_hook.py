"""Tests for output_trim_hook.py (change D).

Positive: a recognised plain runner command is rewritten to go through test_digest.py. Negative controls: compound commands,
pipes, redirects, substitutions, globs, background runs, wrapped commands, other tools, damaged events and damaged
configuration are all passed through unchanged with exit 0. Integration: a fake runner that fails still fails at the end.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import fakes

PKG = fakes.PKG
HOOK = PKG / "CONTROL" / "scripts" / "output_trim_hook.py"
RUNNERS = PKG / "CONTROL" / "examples" / "output_trim_runners.json"
FRAGMENT = PKG / "CONTROL" / "examples" / "claude_hook_fragment_with_trim.json"
RELEASED_FRAGMENT = PKG.parent / "coding" / "CONTROL" / "examples" / "claude_hook_fragment.json"
DIGEST = str(fakes.DIGEST)


def event(command, tool="Bash", **extra):
    tool_input = {"command": command, "description": "Run the tests"}
    tool_input.update(extra)
    return {"session_id": "s", "cwd": "/tmp/example", "hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
            "tool_use_id": "t"}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="trim-test-")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.config = self.tmp / "runners.json"
        self.write_config()

    def write_config(self, **over):
        cfg = {"digest": DIGEST, "default_timeout_seconds": 110,
               "runners": [{"match": ["npm", "test"]}, {"match": ["pytest"]}, {"match": ["python3", "-I", "-m", "unittest"]},
                           {"match": ["go", "test"]}, {"match": ["./fake_runner.sh"]}]}
        cfg.update(over)
        self.config.write_text(json.dumps(cfg))

    def hook(self, stdin, config=None, env=None):
        text = stdin if isinstance(stdin, str) else json.dumps(stdin)
        return subprocess.run([sys.executable, "-I", "-B", str(HOOK), "--config", str(config or self.config)], input=text,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=30,
                              env=dict({"PATH": "/usr/bin:/bin"}, **(env or {})))

    def rewritten(self, command, **extra):
        r = self.hook(event(command, **extra))
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertTrue(r.stdout.strip(), f"{command!r} was not rewritten")
        return json.loads(r.stdout)["hookSpecificOutput"]

    def assertUntouched(self, stdin, config=None):
        r = self.hook(stdin, config)
        self.assertEqual((0, ""), (r.returncode, r.stdout), r.stderr)
        return r


class Rewrites(Base):
    def test_a_plain_runner_command_goes_through_the_digest(self):
        out = self.rewritten("npm test")
        self.assertEqual("PreToolUse", out["hookEventName"])
        self.assertEqual(f"python3 -I {shlex.quote(DIGEST)} --timeout 110 -- npm test", out["updatedInput"]["command"])

    def test_it_never_decides_permission(self):
        r = self.hook(event("npm test"))
        self.assertNotIn("permissionDecision", r.stdout)
        self.assertNotIn("allow", r.stdout.lower())

    def test_other_fields_of_the_input_are_kept(self):
        out = self.rewritten("pytest tests/test_a.py", timeout=300000)
        self.assertEqual("Run the tests", out["updatedInput"]["description"])
        self.assertEqual(300000, out["updatedInput"]["timeout"])

    def test_the_digest_timeout_ends_before_the_tools_own_limit(self):
        self.assertIn("--timeout 295 --", self.rewritten("npm test", timeout=300000)["updatedInput"]["command"])
        self.assertIn("--timeout 1 --", self.rewritten("npm test", timeout=2000)["updatedInput"]["command"])
        self.assertIn("--timeout 110 --", self.rewritten("npm test", timeout="soon")["updatedInput"]["command"])

    def test_arguments_and_quotes_are_kept_word_for_word(self):
        out = self.rewritten('pytest -k "a and b" tests/x.py --maxfail=1')
        self.assertEqual(["pytest", "-k", "a and b", "tests/x.py", "--maxfail=1"], shlex.split(out["updatedInput"]["command"])[6:])

    def test_a_runner_with_flags_in_the_middle(self):
        out = self.rewritten("python3 -I -m unittest discover -s tests")
        self.assertTrue(out["updatedInput"]["command"].endswith("-- python3 -I -m unittest discover -s tests"))

    def test_a_bare_runner_name(self):
        self.assertIn("-- pytest", self.rewritten("pytest")["updatedInput"]["command"])

    def test_the_project_dir_in_the_digest_path_is_expanded(self):
        self.write_config(digest="${CLAUDE_PROJECT_DIR}/" + os.path.relpath(DIGEST, str(PKG)))
        r = self.hook(event("npm test"), env={"CLAUDE_PROJECT_DIR": str(PKG)})
        self.assertIn(shlex.quote(DIGEST), json.loads(r.stdout)["hookSpecificOutput"]["updatedInput"]["command"])

    def test_the_shipped_runner_list_is_usable_and_rewrites_npm_test(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HOOK), "--config", str(RUNNERS)], input=json.dumps(event("npm test")),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                           env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(PKG)})
        # the shipped path points at a project's .claude/skills folder, which does not exist here: passed through, with a reason
        self.assertEqual(0, r.returncode)
        self.assertEqual("", r.stdout)
        self.assertIn("digest script not found", r.stderr)
        cfg = json.loads(RUNNERS.read_text())
        self.assertIn(["npm", "test"], [x["match"] for x in cfg["runners"]])


class LeavesAlone(Base):
    COMMANDS = [
        "cd app && npm test", "npm test | tail -n 5", "npm test > out.txt", "npm test 2>&1", "npm test; echo done", "npm test || true",
        "npm test $(echo a)", "npm test `echo a`", "npm test ${X}", "pytest tests/*.py", "pytest tests/test_?.py", "pytest tests/[ab].py",
        "pytest {a,b}", "pytest ~/x", "pytest !x", "npm test # note", "npm test\nnpm test", "npm test\r", "(npm test)", "npm test &",
        "pytest \\-x", "CI=1 npm test", "echo npm test", "npm testing", "npm", "ls -la", "git status", "", "   ", "npm test < in.txt",
        "python3 -m unittest", "go build ./...", "sudo npm test", "time npm test", "env npm test", "nohup npm test",
        "python3 -I /x/heavy_run.py -- npm test", "python3 -I /x/test_digest.py -- npm test", "./heavy_run.py -- pytest",
        "npm test 'unclosed",
    ]

    def test_each_command_is_passed_through_unchanged(self):
        for c in self.COMMANDS:
            with self.subTest(c):
                self.assertUntouched(event(c))

    def test_a_wrapped_command_is_left_alone_even_when_the_runner_list_would_match_it(self):
        self.write_config(runners=[{"match": ["python3"]}, {"match": ["sh"]}])
        for c in ("python3 /x/test_digest.py -- npm test", "python3 /x/heavy_run.py -- pytest", "sh /x/heavy_run.py -- pytest"):
            with self.subTest(c):
                self.assertUntouched(event(c))
        self.rewritten("python3 other.py")           # control: the same list does rewrite an unwrapped command

    def test_a_background_run_is_left_alone(self):
        self.assertUntouched(event("npm test", run_in_background=True))

    def test_a_foreground_flag_set_to_false_is_still_rewritten(self):
        self.rewritten("npm test", run_in_background=False)

    def test_other_tools_are_left_alone_even_with_a_matching_command_field(self):
        for tool in ("Read", "Write", "Edit", "Grep", "Glob", "Task", "bash", "BashOutput", "mcp__x__Bash", ""):
            with self.subTest(tool):
                self.assertUntouched(event("npm test", tool=tool))

    def test_a_tool_input_that_is_not_an_object(self):
        for bad in ("npm test", ["npm test"], None, 5):
            with self.subTest(bad):
                ev = event("npm test")
                ev["tool_input"] = bad
                self.assertUntouched(ev)

    def test_a_command_that_is_not_text(self):
        for bad in (None, 5, ["npm", "test"], {"a": 1}, True):
            with self.subTest(bad):
                ev = event("npm test")
                ev["tool_input"]["command"] = bad
                self.assertUntouched(ev)


class DamagedInputPassesThrough(Base):
    def test_damaged_events(self):
        for bad in ("", "not json", "[]", "null", "5", '"npm test"', "{", '{"tool_name": "Bash"}', '{"tool_input": {"command": "npm test"}}'):
            with self.subTest(bad):
                self.assertUntouched(bad)

    def test_the_reason_is_on_stderr_not_stdout(self):
        r = self.assertUntouched("not json")
        self.assertIn("passing the command through unchanged", r.stderr)

    def test_damaged_configuration(self):
        cases = {
            "missing file": None, "not json": "{oops", "not an object": "[]", "no runners": json.dumps({"digest": DIGEST}),
            "empty runners": json.dumps({"digest": DIGEST, "runners": []}),
            "runner without match": json.dumps({"digest": DIGEST, "runners": [{"x": 1}]}),
            "empty match": json.dumps({"digest": DIGEST, "runners": [{"match": []}]}),
            "match with a non-word": json.dumps({"digest": DIGEST, "runners": [{"match": ["npm", 3]}]}),
            "no digest": json.dumps({"runners": [{"match": ["npm", "test"]}]}),
            "digest is not a file": json.dumps({"digest": "/nonexistent/test_digest.py", "runners": [{"match": ["npm", "test"]}]}),
            "digest is relative": json.dumps({"digest": "test_digest.py", "runners": [{"match": ["npm", "test"]}]}),
            "digest has an unexpanded variable": json.dumps({"digest": "${OTHER}/test_digest.py", "runners": [{"match": ["npm", "test"]}]}),
            "timeout is zero": json.dumps({"digest": DIGEST, "default_timeout_seconds": 0, "runners": [{"match": ["npm", "test"]}]}),
            "timeout is a string": json.dumps({"digest": DIGEST, "default_timeout_seconds": "9", "runners": [{"match": ["npm", "test"]}]}),
            "timeout is true": json.dumps({"digest": DIGEST, "default_timeout_seconds": True, "runners": [{"match": ["npm", "test"]}]}),
        }
        for name, text in cases.items():
            with self.subTest(name):
                path = self.tmp / "bad.json"
                if text is None:
                    path = self.tmp / "no-such.json"
                else:
                    path.write_text(text)
                self.assertUntouched(event("npm test"), config=path)

    def test_bad_arguments_never_break_the_command(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HOOK), "--bogus"], input=json.dumps(event("npm test")), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual((0, ""), (r.returncode, r.stdout))


class ExitCodeSurvives(Base):
    """A fake runner is rewritten, executed by a shell as the Bash tool would, and its exit code must reach the end."""

    def make_runner(self, code, summary):
        path = self.tmp / "fake_runner.sh"
        path.write_text("#!/bin/sh\n" + summary + f"exit {code}\n")
        path.chmod(0o755)

    def run_rewritten(self):
        out = self.rewritten("./fake_runner.sh")
        return subprocess.run(["/bin/sh", "-c", out["updatedInput"]["command"]], cwd=str(self.tmp), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True, timeout=60, env={"PATH": "/usr/bin:/bin"})

    def test_a_failing_runner_still_fails_with_its_own_code(self):
        self.make_runner(3, "echo 'FAIL: test_x (m.C.test_x)'\necho 'Ran 3 tests in 0.1s'\necho 'FAILED (failures=1)'\n")
        r = self.run_rewritten()
        digest = json.loads(r.stdout)
        self.assertEqual(3, r.returncode)
        self.assertEqual(3, digest["exit_code"])
        self.assertEqual(1, digest["tests"]["failed"])
        self.assertEqual(["FAIL: test_x (m.C.test_x)"], digest["failed_tests"])
        self.assertIn("FAILED (failures=1)", digest["tail"])

    def test_a_passing_runner_passes_and_prints_no_tail(self):
        self.make_runner(0, "echo 'Ran 2 tests in 0.1s'\necho OK\n")
        r = self.run_rewritten()
        self.assertEqual(0, r.returncode)
        self.assertNotIn("tail", json.loads(r.stdout))

    def test_control_the_documented_tail_filter_would_hide_the_failure(self):
        self.make_runner(3, "echo 'FAILED (failures=1)'\n")
        hidden = subprocess.run(["/bin/sh", "-c", "./fake_runner.sh 2>&1 | tail -n 100"], cwd=str(self.tmp), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(0, hidden.returncode)          # the failure is gone: this is why the hook does not pipe
        self.assertNotEqual(0, self.run_rewritten().returncode)

    def test_a_runner_that_is_missing_is_not_a_pass(self):
        self.assertNotEqual(0, self.run_rewritten().returncode)      # no fake_runner.sh was made: 127

    def test_a_runner_killed_by_a_signal_is_not_a_pass(self):
        self.make_runner(0, "kill -9 $$\n")
        self.assertEqual(137, self.run_rewritten().returncode)


class SettingsFragment(unittest.TestCase):
    def setUp(self):
        self.new = json.loads(FRAGMENT.read_text())["hooks"]["PreToolUse"]
        self.old = json.loads(RELEASED_FRAGMENT.read_text())["hooks"]["PreToolUse"]

    def test_the_released_guard_entry_is_kept_unchanged_and_listed_first(self):
        self.assertEqual(self.old[0], self.new[0])
        self.assertEqual("onFailure", next(k for k in self.new[0]["hooks"][0] if k == "onFailure"))
        self.assertEqual("block", self.new[0]["hooks"][0]["onFailure"])

    def test_the_trim_hook_is_a_separate_bash_entry_after_the_guard(self):
        self.assertEqual(2, len(self.new))
        trim = self.new[1]
        self.assertEqual("Bash", trim["matcher"])
        self.assertTrue(any("output_trim_hook.py" in a for a in trim["hooks"][0]["args"]))

    def test_the_trim_hook_cannot_block_a_command(self):
        self.assertNotIn("onFailure", self.new[1]["hooks"][0])

    def test_the_fragment_is_json_with_only_known_hook_fields(self):
        for group in self.new:
            for h in group["hooks"]:
                self.assertLessEqual(set(h), {"type", "command", "args", "timeout", "onFailure"})


if __name__ == "__main__":
    unittest.main()
