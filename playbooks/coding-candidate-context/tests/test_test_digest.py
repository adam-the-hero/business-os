"""Tests for test_digest.py: the exit code reaches the end, the digest tells the truth, a timeout and a signal end the child.
Negative controls: failing command, missing command, not runnable, unwritable log, killed child, ambiguous output."""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import fakes

DIGEST = fakes.DIGEST
PY = sys.executable
# Same start-up as the released runner's own tests: one patched module, a store folder passed in code.
START = ("import importlib.util as u,sys;s=u.spec_from_file_location('h',%r);m=u.module_from_spec(s);s.loader.exec_module(m);"
         "m.LIMITS['floor_share']=0.0;m.volume_is_supported=lambda p:('yes','');sys.exit(m.main(sys.argv[2:],root=sys.argv[1]))")


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def until(fn, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not fn():
        time.sleep(0.05)
    return fn()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="digest-test-")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.log = self.tmp / "run.log"

    def argv(self, command, *opts):
        return [PY, "-I", "-B", str(DIGEST), "--log-file", str(self.log), *opts, "--", *command]

    def digest(self, command, *opts, timeout=60):
        r = subprocess.run(self.argv(command, *opts), stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                           timeout=timeout, stdin=subprocess.DEVNULL)
        data = json.loads(r.stdout) if r.stdout.strip() else None
        return r, data

    @staticmethod
    def py(code):
        return [PY, "-c", code]


class ExitCode(Base):
    def test_success_is_zero_and_the_digest_names_the_exact_command(self):
        r, d = self.digest(self.py("print('fine')"))
        self.assertEqual((0, 0), (r.returncode, d["exit_code"]))
        self.assertEqual(f"{PY} -c 'print('\"'\"'fine'\"'\"')'", d["command"])
        self.assertNotIn("tail", d)
        self.assertEqual("exited", d["ended"])
        self.assertIs(d["self_attested_only"], True)
        self.assertIn("fine", self.log.read_text())

    def test_a_failing_command_gives_a_nonzero_code_that_is_the_childs_own(self):
        for code in (1, 3, 42):
            with self.subTest(code):
                r, d = self.digest(self.py(f"import sys; print('boom'); sys.exit({code})"))
                self.assertEqual((code, code), (r.returncode, d["exit_code"]))

    def test_the_tail_appears_only_on_failure_and_honours_the_limit(self):
        script = "import sys\nfor i in range(100): print('line', i)\nsys.exit(1)"
        r, d = self.digest(self.py(script), "--tail", "3")
        self.assertEqual(["line 97", "line 98", "line 99"], d["tail"])
        r, d = self.digest(self.py("for i in range(100): print('line', i)"), "--tail", "3")
        self.assertNotIn("tail", d)

    def test_tail_zero_still_keeps_the_exit_code(self):
        r, d = self.digest(self.py("import sys; sys.exit(5)"), "--tail", "0")
        self.assertEqual(5, r.returncode)
        self.assertEqual([], d["tail"])

    def test_stderr_is_in_the_log_too(self):
        self.digest(self.py("import sys; sys.stderr.write('to stderr\\n')"))
        self.assertIn("to stderr", self.log.read_text())

    def test_missing_command_is_127(self):
        r, d = self.digest(["/nonexistent/command-xyz"])
        self.assertEqual((127, 127), (r.returncode, d["exit_code"]))
        self.assertIn("not found", d["error"])

    def test_a_file_that_cannot_run_is_126(self):
        plain = self.tmp / "plain.txt"
        plain.write_text("no")
        r, d = self.digest([str(plain)])
        self.assertEqual(126, r.returncode)
        self.assertIn("could not be run", d["error"])

    def test_a_child_killed_by_a_signal_gives_128_plus_the_number(self):
        r, d = self.digest(self.py("import os, signal; os.kill(os.getpid(), signal.SIGKILL)"))
        self.assertEqual((137, 137), (r.returncode, d["exit_code"]))

    def test_no_shell_is_used(self):
        r, d = self.digest(self.py("print('a;b')") + [], timeout=30)
        self.assertEqual(0, r.returncode)
        r, d = self.digest(["echo", "x; exit 9"])
        self.assertEqual(0, r.returncode)          # the whole string was one argument to echo
        self.assertIn("x; exit 9", self.log.read_text())


class Counts(Base):
    def test_unittest_counts_and_failed_names(self):
        suite = self.tmp / "t_suite.py"
        suite.write_text("import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): pass\n"
                         "    def test_bad(self): self.fail('no')\n    @unittest.skip('x')\n    def test_skipped(self): pass\n"
                         "    def test_err(self): 1/0\nunittest.main()\n")
        r, d = self.digest([PY, "-I", "-B", str(suite)])
        self.assertEqual(1, r.returncode)
        self.assertEqual({"framework": "unittest", "total": 4, "failed": 2, "skipped": 1, "passed": 1}, d["tests"])
        self.assertTrue(any(n.startswith("FAIL: test_bad") for n in d["failed_tests"]), d["failed_tests"])
        self.assertTrue(any(n.startswith("ERROR: test_err") for n in d["failed_tests"]))

    def test_unittest_success(self):
        suite = self.tmp / "ok_suite.py"
        suite.write_text("import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): pass\nunittest.main()\n")
        r, d = self.digest([PY, "-I", "-B", str(suite)])
        self.assertEqual((0, 2, 0), (r.returncode, d["tests"]["passed"], d["tests"]["failed"]))

    def test_pytest_style_summary(self):
        text = "FAILED tests/test_a.py::test_x - assert 1 == 2\\n=== 2 failed, 10 passed, 1 skipped in 0.12s ===\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}'); sys.exit(1)"))
        self.assertEqual({"framework": "pytest", "total": 13, "failed": 2, "skipped": 1, "passed": 10}, d["tests"])
        self.assertEqual(["FAILED tests/test_a.py::test_x - assert 1 == 2"], d["failed_tests"])

    def test_unittests_failed_summary_line_is_not_a_test_name(self):
        text = "FAIL: test_x (m.C.test_x)\\nRan 1 test in 0.1s\\nFAILED (failures=1)\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}'); sys.exit(1)"))
        self.assertEqual(["FAIL: test_x (m.C.test_x)"], d["failed_tests"])

    def test_pytest_collection_error_is_a_name(self):
        text = "ERROR tests/test_b.py - ImportError: no module\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}'); sys.exit(2)"))
        self.assertEqual(["ERROR tests/test_b.py - ImportError: no module"], d["failed_tests"])

    def test_jest_style_summary(self):
        text = "Test Suites: 1 failed, 1 total\\nTests:       1 failed, 4 passed, 5 total\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}'); sys.exit(1)"))
        self.assertEqual({"framework": "jest", "total": 5, "failed": 1, "skipped": 0, "passed": 4}, d["tests"])

    def test_go_style_summary(self):
        text = "--- FAIL: TestThing (0.00s)\\nFAIL\\texample.com/a\\t0.1s\\nok  \\texample.com/b\\t0.2s\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}'); sys.exit(1)"))
        self.assertEqual("go", d["tests"]["framework"])
        self.assertEqual((1, 1), (d["tests"]["packages_ok"], d["tests"]["packages_failed"]))
        self.assertEqual(["--- FAIL: TestThing (0.00s)"], d["failed_tests"])

    def test_unrecognised_output_is_unknown_not_zero(self):
        r, d = self.digest(self.py("print('all done, nothing to see')"))
        self.assertEqual({"framework": "unknown", "total": None, "failed": None, "skipped": None, "passed": None}, d["tests"])

    def test_two_frameworks_in_one_log_are_unknown(self):
        text = "Ran 3 tests in 0.1s\\nOK\\n=== 1 passed in 0.01s ===\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}')"))
        self.assertEqual("unknown", d["tests"]["framework"])

    def test_the_last_summary_wins(self):
        text = "Ran 9 tests in 0.1s\\nFAILED (failures=9)\\nRan 2 tests in 0.1s\\nOK\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}')"))
        self.assertEqual((2, 0), (d["tests"]["total"], d["tests"]["failed"]))

    def test_a_green_summary_does_not_change_a_failing_exit_code(self):
        text = "Ran 2 tests in 0.1s\\nOK\\n"
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{text}'); sys.exit(4)"))
        self.assertEqual(4, r.returncode)
        self.assertEqual(0, d["tests"]["failed"])

    def test_failed_names_are_capped(self):
        lines = "".join(f"FAIL: test_{i} (m.C.test_{i})\\n" for i in range(30))
        r, d = self.digest(self.py(f"import sys; sys.stdout.write('{lines}'); sys.exit(1)"), "--max-names", "5")
        self.assertEqual((5, 25), (len(d["failed_tests"]), d["failed_tests_not_listed"]))

    def test_a_long_line_in_the_tail_is_cut(self):
        r, d = self.digest(self.py("import sys; print('x' * 5000); sys.exit(1)"))
        self.assertTrue(all(len(l) <= 300 for l in d["tail"]))


class TimeoutAndSignals(Base):
    def test_timeout_ends_the_child_and_gives_124(self):
        pidfile = self.tmp / "pid"
        start = time.monotonic()
        r, d = self.digest(self.py(f"import os, time; open({str(pidfile)!r}, 'w').write(str(os.getpid())); time.sleep(60)"), "--timeout", "1")
        self.assertEqual((124, 124, "timeout"), (r.returncode, d["exit_code"], d["ended"]))
        self.assertLess(time.monotonic() - start, 30)
        self.assertFalse(alive(int(pidfile.read_text())))

    def test_a_child_that_ignores_sigterm_is_killed_after_the_grace_period(self):
        code = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"
        start = time.monotonic()
        r, d = self.digest(self.py(code), "--timeout", "1")
        self.assertEqual(124, r.returncode)
        self.assertGreaterEqual(time.monotonic() - start, 5)

    def signalled(self, signum, expected):
        pidfile = self.tmp / "pid"
        p = subprocess.Popen(self.argv(self.py(f"import os, time; open({str(pidfile)!r}, 'w').write(str(os.getpid())); time.sleep(60)")),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.addCleanup(lambda: p.poll() is None and p.kill())
        self.assertTrue(until(lambda: pidfile.exists() and pidfile.read_text().isdigit()))
        child = int(pidfile.read_text())
        p.send_signal(signum)
        out, _ = p.communicate(timeout=30)
        self.assertEqual(expected, p.returncode)
        self.assertEqual(("signal", expected), (json.loads(out)["ended"], json.loads(out)["exit_code"]))
        self.assertFalse(alive(child))

    def test_sigterm_ends_the_child_and_gives_143(self):
        self.signalled(signal.SIGTERM, 143)

    def test_sigint_ends_the_child_and_gives_130(self):
        self.signalled(signal.SIGINT, 130)


class UsageAndLog(Base):
    def test_no_command_is_a_usage_error_with_no_digest(self):
        r = subprocess.run([PY, "-I", "-B", str(DIGEST), "--log-file", str(self.log), "--"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        self.assertEqual((2, ""), (r.returncode, r.stdout))

    def test_bad_options_are_usage_errors(self):
        for opts in (["--timeout", "0"], ["--timeout", "-3"], ["--tail", "-1"], ["--tail", "999"], ["--max-names", "101"]):
            with self.subTest(opts):
                r = subprocess.run(self.argv(self.py("pass"), *opts), stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                self.assertEqual((2, ""), (r.returncode, r.stdout))

    def test_a_log_that_cannot_be_created_means_nothing_runs(self):
        marker = self.tmp / "ran"
        argv = [PY, "-I", "-B", str(DIGEST), "--log-file", str(self.tmp / "no-folder" / "x.log"), "--", *self.py(f"open({str(marker)!r}, 'w')")]
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual((2, ""), (r.returncode, r.stdout))
        self.assertIn("nothing was run", r.stderr)
        self.assertFalse(marker.exists())

    def test_a_log_path_that_is_a_symlink_is_refused(self):
        target = self.tmp / "target"
        target.write_text("keep")
        link = self.tmp / "link.log"
        link.symlink_to(target)
        r = subprocess.run([PY, "-I", "-B", str(DIGEST), "--log-file", str(link), "--", *self.py("print(1)")], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(2, r.returncode)
        self.assertEqual("keep", target.read_text())

    def test_the_default_log_is_private_and_named_in_the_digest(self):
        env = dict(os.environ, TMPDIR=str(self.tmp))
        r = subprocess.run([PY, "-I", "-B", str(DIGEST), "--", *self.py("print('hi')")], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=env)
        d = json.loads(r.stdout)
        path = Path(d["log"])
        self.assertEqual(self.tmp, path.parent)
        self.assertEqual(0o600, path.stat().st_mode & 0o777)
        self.assertIn("hi", path.read_text())


class InsideTheRunner(Base):
    """The digest must work inside heavy_run.py, and the runner must hand the exit code on."""

    def runner(self, command):
        argv = [PY, "-I", "-B", "-c", START % str(fakes.HEAVY_RUN), str(self.tmp / "store"), "--floor-gb", "0", "--",
                PY, "-I", "-B", str(DIGEST), "--log-file", str(self.log), "--", *command]
        return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=120)

    def test_success_inside_heavy_run(self):
        r = self.runner(self.py("print('inside')"))
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertEqual(0, json.loads(r.stdout)["exit_code"])
        self.assertIn("inside", self.log.read_text())

    def test_a_failure_inside_heavy_run_keeps_its_exit_code(self):
        r = self.runner(self.py("import sys; print('no'); sys.exit(7)"))
        self.assertEqual(7, r.returncode, r.stderr)
        self.assertEqual(7, json.loads(r.stdout)["exit_code"])


if __name__ == "__main__":
    unittest.main()
