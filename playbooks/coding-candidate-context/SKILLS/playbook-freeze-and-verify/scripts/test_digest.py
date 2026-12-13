#!/usr/bin/env python3
"""Run a test command and print a short digest; the full log goes to a file and the exit code is kept.

    python3 -I test_digest.py [--timeout SEC] [--tail N] [--max-names N] [--log-file PATH] -- COMMAND ...

The digest is one JSON object: the exact command, the exit code, the elapsed time, test counts when the output
shows them (unittest, pytest, jest, go test; otherwise "unknown"), the names of failed tests, the last N lines of
the log only when the run failed, and the path of the full log. Nothing is piped, so the code cannot be hidden.

Exit status: the command's own code; 128+n when a signal ended it; 127 not found, 126 not runnable; 124 when
--timeout ended it; 2 for a usage error or when the log cannot be created (then nothing was run, and no digest
is printed). The code is the child's own, as seen by the script; a digest line is the child's text, not proof.

The command runs in this script's process group, so inside heavy_run.py a runner that ends the group ends it too
(no new session or group is made). On a timeout or a signal the command is sent SIGTERM, and after 5 seconds
SIGKILL; a process the command left behind is not reached. Inside heavy_run.py the default log lives in the
run's private TMPDIR, which the runner removes when the run ends: pass --log-file to keep it.
Python 3.9 or later, standard library only; one subprocess, with a time limit (default 3600 s).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from collections import deque

GRACE = 5.0
WINDOW = 1 << 16        # counts are read from the last 64 KiB of the log: the last summary wins
LINE_MAX = 300
SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)

UNITTEST_RAN = re.compile(r"^Ran (\d+) tests? in [\d.]+s\s*$", re.M)
UNITTEST_END = re.compile(r"^(OK|FAILED)(?: \(([^)]*)\))?\s*$", re.M)
PYTEST_END = re.compile(r"^=+ (.*?) in [\d.]+s(?: \([^)]*\))? =+\s*$", re.M)
JEST_TESTS = re.compile(r"^Tests:\s+(.*?)\s*$", re.M)
GO_PKG = re.compile(r"^(ok|FAIL)\s+\S+", re.M)
NAME_RULES = (
    re.compile(r"^((?:FAIL|ERROR): .+)$"),             # unittest
    re.compile(r"^((?:FAILED|ERROR) \S+(?:::|\.py\b).*)$"),   # pytest short summary (not unittest's "FAILED (failures=1)")
    re.compile(r"^(--- FAIL: \S+.*)$"),                 # go test
    re.compile(r"^\s*(● .+)$"),                    # jest failure heading
)


def pairs(text):
    """'2 failed, 10 passed' -> {'failed': 2, 'passed': 10}"""
    out = {}
    for m in re.finditer(r"(\d+) ([a-z ]+?)(?:,|$)", text.replace(", ", ",")):
        out[m.group(2).strip()] = int(m.group(1))
    return out


def parse_unittest(window):
    ran = UNITTEST_RAN.findall(window)
    ends = UNITTEST_END.findall(window)
    if not ran or not ends:
        return None
    total = int(ran[-1])
    kv = {k.strip(): int(v) for k, v in re.findall(r"([a-z ]+)=(\d+)", ends[-1][1])}
    failed, errors, skipped = kv.get("failures", 0), kv.get("errors", 0), kv.get("skipped", 0)
    return {"framework": "unittest", "total": total, "failed": failed + errors, "skipped": skipped,
            "passed": max(total - failed - errors - skipped, 0)}


def parse_pytest(window):
    m = list(PYTEST_END.finditer(window))
    if not m:
        return None
    p = pairs(m[-1].group(1))
    if not p or not set(p) & {"passed", "failed", "error", "errors", "skipped", "deselected", "xfailed", "xpassed"}:
        return None
    failed = p.get("failed", 0) + p.get("error", 0) + p.get("errors", 0)
    skipped = p.get("skipped", 0)
    passed = p.get("passed", 0)
    return {"framework": "pytest", "total": passed + failed + skipped, "failed": failed, "skipped": skipped, "passed": passed}


def parse_jest(window):
    m = list(JEST_TESTS.finditer(window))
    if not m:
        return None
    p = pairs(m[-1].group(1))
    if "total" not in p:
        return None
    return {"framework": "jest", "total": p["total"], "failed": p.get("failed", 0), "skipped": p.get("skipped", 0),
            "passed": p.get("passed", 0)}


def parse_go(window):
    pk = GO_PKG.findall(window)
    if not pk:
        return None
    return {"framework": "go", "total": None, "failed": None, "skipped": None, "passed": None,
            "packages_ok": pk.count("ok"), "packages_failed": pk.count("FAIL")}


def parse_counts(window):
    found = [r for r in (parse_unittest(window), parse_pytest(window), parse_jest(window), parse_go(window)) if r]
    if len(found) != 1:         # none, or two frameworks claim the same log: not known
        return {"framework": "unknown", "total": None, "failed": None, "skipped": None, "passed": None}
    return found[0]


def scan_log(path, max_names, tail_n):
    """One pass over the log: the last window, the failed test names and the last lines. Never reads it all at once."""
    names, more, tail = [], 0, deque(maxlen=max(tail_n, 0))
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(size - WINDOW, 0))
        window = f.read().decode("utf-8", "replace")
        f.seek(0)
        for raw in f:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            tail.append(line[:LINE_MAX])
            for rule in NAME_RULES:
                m = rule.match(line)
                if m:
                    if len(names) < max_names:
                        names.append(m.group(1)[:200])
                    else:
                        more += 1
                    break
    return window, names, more, list(tail)


class Stop(Exception):
    def __init__(self, signum):
        self.signum = signum


def run_child(command, log, timeout):
    """Returns (code, how) where how is 'exited', 'timeout' or 'signal'. The child's output goes to the log file."""
    def handler(signum, frame):
        raise Stop(signum)

    old = {s: signal.signal(s, handler) for s in SIGNALS}
    how, signum = "exited", None
    try:
        try:
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, shell=False)
        except FileNotFoundError:
            return 127, "not_found", None
        except OSError:
            return 126, "not_runnable", None
        except Stop as stop:                # a signal arrived before the command started
            return 0, "signal", stop.signum
        try:
            code = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            how = "timeout"
            code = end_child(child)
        except Stop as stop:
            how, signum = "signal", stop.signum
            code = end_child(child)
        return code, how, signum
    finally:
        for s, h in old.items():
            signal.signal(s, h)


def end_child(child):
    child.terminate()
    try:
        return child.wait(timeout=GRACE)
    except subprocess.TimeoutExpired:
        child.kill()
        return child.wait()


def shell_code(code):
    return 128 - code if code < 0 else code


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], usage="test_digest.py [options] -- COMMAND ...")
    ap.add_argument("--timeout", type=float, default=3600.0)
    ap.add_argument("--tail", type=int, default=40)
    ap.add_argument("--max-names", type=int, default=20)
    ap.add_argument("--log-file")
    ap.add_argument("command", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or not (0 < args.timeout <= 86400) or not (0 <= args.tail <= 200) or not (0 <= args.max_names <= 100):
        ap.error("give a command after --, a --timeout up to 86400, --tail up to 200 and --max-names up to 100")
    try:
        if args.log_file:
            fd = os.open(args.log_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
            path = os.path.abspath(args.log_file)
        else:
            fd, path = tempfile.mkstemp(prefix="test-digest-", suffix=".log")
    except OSError as exc:
        print(f"test_digest: cannot create the log, nothing was run: {exc.strerror or exc}", file=sys.stderr)
        return 2
    start = time.monotonic()
    with os.fdopen(fd, "wb", buffering=0) as log:
        code, how, signum = run_child(command, log, args.timeout)
    elapsed = time.monotonic() - start
    exit_code = {"timeout": 124}.get(how, 128 + signum if how == "signal" else shell_code(code))
    digest = {"self_attested_only": True, "command": shlex.join(command), "exit_code": exit_code, "ended": how,
              "seconds": round(elapsed, 2), "log": path}
    if how in ("not_found", "not_runnable"):
        digest["error"] = "the command was not found" if how == "not_found" else "the command could not be run"
    try:
        window, names, more, tail = scan_log(path, args.max_names, args.tail)
        digest["tests"] = parse_counts(window)
        digest["failed_tests"] = names
        if more:
            digest["failed_tests_not_listed"] = more
        if exit_code != 0:
            digest["tail"] = tail
    except OSError as exc:
        digest["tests"] = {"framework": "unknown"}
        digest["digest_error"] = f"the log could not be read back: {exc.strerror or exc}"
    print(json.dumps(digest, indent=1))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
