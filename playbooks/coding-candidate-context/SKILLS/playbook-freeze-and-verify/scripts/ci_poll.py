#!/usr/bin/env python3
"""Watch one CI run with one poller, at a fixed interval, and print a line only when its state changes.

    python3 -I ci_poll.py [--interval SEC] [--max-minutes N] [--repo OWNER/REPO] [--lock-dir DIR] RUN_ID

Reads the run with `gh run view RUN_ID --json ...`. One poller per run: a lock file makes a second poller of the
same run refuse to start. The lock is released by the system when this process ends, however it ends, so a dead
poller never blocks a later one. The default interval is 120 s: parallel watchers use up the hosting API's
request limit, so do not run several and do not go much below it.

Exit status:
  0   the run completed with conclusion success
  1   the run completed with any other conclusion (failure, cancelled, skipped, neutral and so on)
  75  the time limit (--max-minutes, default 60) ended the watch; the run was still going
  2   error: gh is missing, fails or prints damaged JSON (after --max-errors reads in a row), a bad run id,
      the lock folder is not private, or another poller already watches this run (it says REFUSED)
  128+n  a signal ended it
Output is self-attested by gh: self_attested_only. Python 3.9 or later, standard library only; every gh call has a
time limit and no shell is used.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

FIELDS = "status,conclusion,name,headSha,url,jobs"
ENV = {"GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1", "LC_ALL": "C"}
SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


class Stop(Exception):
    def __init__(self, signum):
        self.signum = signum


class Fail(Exception):
    """One read failed. Carries a short reason."""


def say(text):
    print(time.strftime("%H:%M:%SZ", time.gmtime()) + " " + text, flush=True)


def read_run(run_id, repo, timeout):
    cmd = ["gh", "run", "view", run_id, "--json", FIELDS] + (["--repo", repo] if repo else [])
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=timeout,
                           env=dict(os.environ, **ENV), shell=False)
    except FileNotFoundError:
        raise Fail("gh is not installed")
    except subprocess.TimeoutExpired:
        raise Fail(f"gh did not answer within {timeout:g} s")
    except OSError as exc:
        raise Fail(f"gh could not run: {exc.strerror or exc}")
    if p.returncode != 0:
        raise Fail("gh failed: " + (p.stderr.strip().splitlines() or ["no message"])[0][:120])
    try:
        data = json.loads(p.stdout)
    except ValueError:
        raise Fail("gh printed damaged JSON")
    if not isinstance(data, dict) or not isinstance(data.get("status"), str):
        raise Fail("gh printed JSON without a run status")
    jobs = data.get("jobs", [])
    if not isinstance(jobs, list):
        raise Fail("gh printed jobs that are not a list")
    done = sum(1 for j in jobs if isinstance(j, dict) and j.get("status") == "completed")
    return {"status": data["status"], "conclusion": data.get("conclusion") or "", "jobs_done": done, "jobs_total": len(jobs),
            "name": str(data.get("name", ""))[:60]}


def take_lock(run_id, repo, lock_dir):
    """Hold a lock for this run until the process ends. Returns the open file, or raises Fail."""
    base = lock_dir or os.path.join(tempfile.gettempdir(), f"ci-poll-locks-{os.geteuid()}")
    try:
        os.mkdir(base, 0o700)
    except FileExistsError:
        pass
    except OSError as exc:
        raise Fail(f"lock folder cannot be made: {exc.strerror or exc}")
    st = os.lstat(base)
    if not os.path.isdir(base) or os.path.islink(base) or st.st_uid != os.geteuid() or st.st_mode & 0o077:
        raise Fail(f"lock folder {base} is not private to this account")
    key = re.sub(r"[^A-Za-z0-9._-]", "_", f"{repo or 'default'}-{run_id}")
    fd = os.open(os.path.join(base, f"ci-poll-{key}.lock"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise Fail(f"REFUSED: another poller already watches run {run_id}")
    return fd


def describe(s):
    text = s["status"] + (f" {s['conclusion']}" if s["conclusion"] else "")
    return f"{text} ({s['jobs_done']} of {s['jobs_total']} jobs done)" if s["jobs_total"] else text


def poll(args):
    deadline = time.monotonic() + args.max_minutes * 60
    last, errors = None, 0
    while True:
        try:
            s = read_run(args.run_id, args.repo, args.call_timeout)
            errors = 0
        except Fail as exc:
            errors += 1
            if errors >= args.max_errors:
                say(f"run {args.run_id}: cannot be read, {exc}")
                return 2
            s = None
        if s is not None:
            state = (s["status"], s["conclusion"], s["jobs_done"], s["jobs_total"])
            if state != last:
                say(f"run {args.run_id}: {describe(s)}")
                last = state
            if s["status"] == "completed":
                return 0 if s["conclusion"] == "success" else 1
        left = deadline - time.monotonic()
        if left <= 0:
            say(f"run {args.run_id}: still not completed after {args.max_minutes:g} minutes, watch ended")
            return 75
        time.sleep(min(args.interval, left))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run_id")
    ap.add_argument("--interval", type=float, default=120.0)
    ap.add_argument("--max-minutes", type=float, default=60.0)
    ap.add_argument("--repo")
    ap.add_argument("--lock-dir")
    ap.add_argument("--max-errors", type=int, default=3)
    ap.add_argument("--call-timeout", type=float, default=60.0)
    args = ap.parse_args(argv)
    if (not re.fullmatch(r"\d{1,20}", args.run_id) or not (0 < args.interval <= 3600) or not (0 < args.max_minutes <= 1440)
            or not (1 <= args.max_errors <= 20) or not (0 < args.call_timeout <= 600)
            or (args.repo is not None and not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", args.repo))):
        ap.error("RUN_ID must be digits; --interval up to 3600, --max-minutes up to 1440, --repo OWNER/REPO")

    def handler(signum, frame):
        raise Stop(signum)

    old = {s: signal.signal(s, handler) for s in SIGNALS}
    try:
        try:
            lock = take_lock(args.run_id, args.repo, args.lock_dir)
        except (Fail, OSError) as exc:
            print(f"ci_poll: {exc}", file=sys.stderr)
            return 2
        try:
            return poll(args)
        finally:
            os.close(lock)
    except Stop as stop:
        say(f"run {args.run_id}: watch ended by signal {stop.signum}")
        return 128 + stop.signum
    finally:
        for s, h in old.items():
            signal.signal(s, h)


if __name__ == "__main__":
    sys.exit(main())
