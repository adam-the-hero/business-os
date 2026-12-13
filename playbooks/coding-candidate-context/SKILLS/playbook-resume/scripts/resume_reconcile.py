#!/usr/bin/env python3
"""Read the state a resuming lead must reconcile and print it as one short JSON object.

    python3 -I resume_reconcile.py [--repo DIR] [--resume-point FILE] [--store DIR] [--timeout SEC] [--max-entries N]

Read-only. It runs only `git` (rev-parse, symbolic-ref, status, worktree list, merge-base, cat-file) and `gh`
(pr list, run list), each with a time limit and no shell, and it reads files. It changes nothing and takes no lock.
Every reading is self-attested by the tools that gave it: the output says so (self_attested_only). A reading that
cannot be taken is "unknown", never an empty list and never "clean".

Heavy-job queue: heavy_run.py has no read-only status command (v6.11 and the 6.12 candidate checked in code), so
the store (default ~/.playbook-heavy of this account) is read directly: a hold, run records that did not record
their end, and a leftover run folder. A job that is running right now is NOT detected; no_open_record means only
that no record is open.

Resume point: a Markdown file (default RESUME_POINT.md in the repository root). The first line that mentions SHA
and holds a hexadecimal word of 7 to 40 characters is the recorded SHA.

Verdict and exit status:
  0  consistent: every reading was taken and nothing diverges
  1  divergent (a recorded SHA that is not HEAD, an open run record, a hold, a failed CI run for HEAD) or
     unknown (some reading could not be taken). The verdict field says which; unknown is never consistent
  2  error: not a Git repository, a tool printed damaged JSON, or bad arguments
Python 3.9 or later, standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import pwd
import re
import subprocess
import sys
from pathlib import Path

HEX = re.compile(r"\b[0-9a-f]{7,40}\b")
RUN_NAME = re.compile(r"(run-[0-9a-f]{16})(\.json)?\Z")
FAILED = {"failure", "cancelled", "timed_out", "startup_failure", "action_required", "stale"}
ENV = {"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1", "LC_ALL": "C"}


class Unknown(Exception):
    """A reading could not be taken (tool missing, failed or too slow)."""


class Damaged(Exception):
    """A tool answered with output that cannot be read: an error, not an unknown."""


def run(cmd, cwd, timeout):
    if cwd is not None and not os.path.isdir(cwd):
        raise Unknown(f"folder {cwd} does not exist")
    try:
        p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                           timeout=timeout, env=dict(os.environ, **ENV), shell=False)
    except FileNotFoundError:
        raise Unknown(f"{cmd[0]} is not installed")
    except subprocess.TimeoutExpired:
        raise Unknown(f"{cmd[0]} {cmd[1]} did not answer within {timeout:g} s")
    except OSError as exc:
        raise Unknown(f"{cmd[0]} could not run: {exc.strerror or exc}")
    return p.returncode, p.stdout, p.stderr


def git(args, cwd, timeout):
    rc, out, err = run(["git"] + args, cwd, timeout)
    if rc != 0:
        raise Unknown(f"git {args[0]} failed: {(err.strip().splitlines() or ['no message'])[0][:120]}")
    return out


def gh_json(args, cwd, timeout):
    rc, out, err = run(["gh"] + args, cwd, timeout)
    if rc != 0:
        raise Unknown(f"gh {args[0]} {args[1]} failed: {(err.strip().splitlines() or ['no message'])[0][:120]}")
    try:
        value = json.loads(out)
    except ValueError:
        raise Damaged(f"gh {args[0]} {args[1]} printed damaged JSON")
    if not isinstance(value, list):
        raise Damaged(f"gh {args[0]} {args[1]} did not print a JSON list")
    return value


def read_branch(cwd, t):
    rc, out, _ = run(["git", "symbolic-ref", "--short", "-q", "HEAD"], cwd, t)
    if rc == 0 and out.strip():
        return out.strip()
    if rc == 1:
        return "(detached)"
    raise Unknown("git symbolic-ref failed")


def read_status(cwd, t, n):
    lines = [l for l in git(["status", "--porcelain"], cwd, t).split("\n") if l]
    counts = {"modified": 0, "added": 0, "deleted": 0, "renamed": 0, "untracked": 0, "conflicted": 0, "other": 0}
    for l in lines:
        x, y = l[0], l[1]
        if l.startswith("??"):
            counts["untracked"] += 1
        elif "U" in (x, y) or (x, y) in (("A", "A"), ("D", "D")):
            counts["conflicted"] += 1
        elif "R" in (x, y):
            counts["renamed"] += 1
        elif "D" in (x, y):
            counts["deleted"] += 1
        elif "A" in (x, y):
            counts["added"] += 1
        elif "M" in (x, y):
            counts["modified"] += 1
        else:
            counts["other"] += 1
    return {"state": "dirty" if lines else "clean", "counts": counts, "first": [l[:120] for l in lines[:n]], "total": len(lines)}


def read_worktrees(cwd, t, n):
    paths = [l[len("worktree "):] for l in git(["worktree", "list", "--porcelain"], cwd, t).split("\n") if l.startswith("worktree ")]
    return {"count": len(paths), "first": paths[:n]}


def read_prs(cwd, t, n):
    prs = gh_json(["pr", "list", "--state", "open", "--json", "number,title,headRefName", "--limit", "30"], cwd, t)
    first = []
    for p in prs[:n]:
        if not isinstance(p, dict) or "number" not in p:
            raise Damaged("gh pr list printed an entry without a number")
        first.append({"number": p["number"], "title": str(p.get("title", ""))[:80], "branch": str(p.get("headRefName", ""))[:60]})
    return {"count": len(prs), "first": first}


def read_ci(cwd, t, sha, n):
    runs = gh_json(["run", "list", "--commit", sha, "--json", "databaseId,status,conclusion,workflowName", "--limit", "20"], cwd, t)
    for r in runs:
        if not isinstance(r, dict) or "status" not in r:
            raise Damaged("gh run list printed an entry without a status")
    if not runs:
        state = "none"
    elif any(r.get("status") == "completed" and r.get("conclusion") in FAILED for r in runs):
        state = "failure"
    elif any(r.get("status") != "completed" for r in runs):
        state = "pending"
    elif all(r.get("conclusion") == "success" for r in runs):
        state = "success"
    else:
        state = "other"
    first = [{"id": r.get("databaseId"), "workflow": str(r.get("workflowName", ""))[:50], "status": r.get("status"), "conclusion": r.get("conclusion") or None} for r in runs[:n]]
    return {"state": state, "count": len(runs), "first": first}


def read_json_file(path):
    with open(path, "rb") as f:
        value = json.loads(f.read(1 << 16).decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("not an object")
    return value


def read_store(store, n):
    """The heavy-job store, read only. Returns the answer; a store that cannot be read is Unknown."""
    try:
        st = os.lstat(store)
    except FileNotFoundError:
        return {"state": "absent", "path": store}
    except OSError as exc:
        raise Unknown(f"heavy store cannot be read: {exc.strerror or exc}")
    if not os.path.isdir(store) or os.path.islink(store):
        raise Unknown("heavy store is not a plain folder")
    try:
        names = os.listdir(store)
    except OSError as exc:
        raise Unknown(f"heavy store cannot be listed: {exc.strerror or exc}")
    out = {"path": store, "hold": None, "open_runs": [], "queue_tickets": None}
    try:
        if "hold" in names:
            h = read_json_file(os.path.join(store, "hold"))
            out["hold"] = {k: str(h.get(k))[:100] for k in ("when", "who", "why")}
        runs = sorted({RUN_NAME.match(x).group(1) for x in names if RUN_NAME.match(x)})
        for r in runs:
            record = os.path.join(store, r + ".json")
            closed = read_json_file(record).get("closed") is True if os.path.exists(record) else False
            if not closed:
                out["open_runs"].append(r)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise Unknown(f"heavy store has a record that cannot be read: {exc}")
    if "queue" in names and os.path.isdir(os.path.join(store, "queue")):
        out["queue_tickets"] = len(os.listdir(os.path.join(store, "queue")))
    out["open_runs"] = out["open_runs"][:n]
    out["state"] = "hold" if out["hold"] else "open_runs" if out["open_runs"] else "no_open_record"
    return out


def read_resume_point(path, head, cwd, t):
    p = Path(path)
    if not p.is_file():
        return {"present": False, "path": str(p)}
    try:
        text = p.read_bytes()[: 1 << 16].decode("utf-8", "replace")
    except OSError as exc:
        raise Unknown(f"resume point cannot be read: {exc.strerror or exc}")
    recorded = None
    for line in text.split("\n"):
        if "sha" in line.lower():
            m = HEX.search(line)
            if m:
                recorded = m.group(0)
                break
    out = {"present": True, "path": str(p), "recorded_sha": recorded}
    if recorded is None:
        out["relation"] = "unknown"
        return out
    if head is None:
        out["relation"] = "unknown"
        return out
    if head.startswith(recorded):
        out["relation"] = "equal"
        return out
    rc, _, _ = run(["git", "cat-file", "-e", recorded + "^{commit}"], cwd, t)
    if rc != 0:
        out["relation"] = "missing"
        return out
    rc, _, _ = run(["git", "merge-base", "--is-ancestor", recorded, head], cwd, t)
    out["relation"] = "behind_head" if rc == 0 else "not_ancestor" if rc == 1 else "unknown"
    return out


def gather(args):
    t, n = args.timeout, args.max_entries
    result = {"self_attested_only": True, "repo": None}
    unknowns, divergences = [], []

    def take(key, fn):
        try:
            result[key] = fn()
        except Unknown as exc:
            result[key] = {"state": "unknown", "reason": str(exc)}
            unknowns.append(key)

    try:
        top = git(["rev-parse", "--show-toplevel"], args.repo, t).strip()
    except Unknown as exc:
        raise Damaged(f"not a Git repository, or git is unavailable: {exc}")
    result["repo"] = top
    take("branch", lambda: read_branch(top, t))
    head = {}

    def read_head():
        head["sha"] = git(["rev-parse", "HEAD"], top, t).strip()
        head["tree"] = git(["rev-parse", "HEAD^{tree}"], top, t).strip()
        return dict(head)

    take("head", read_head)
    take("status", lambda: read_status(top, t, n))
    take("worktrees", lambda: read_worktrees(top, t, n))
    take("pull_requests", lambda: read_prs(top, t, n))
    if head.get("sha"):
        take("ci_for_head", lambda: read_ci(top, t, head["sha"], n))
        if result["ci_for_head"].get("state") == "failure":
            divergences.append("CI failed for HEAD")
    else:
        result["ci_for_head"] = {"state": "unknown", "reason": "HEAD is not known"}
        unknowns.append("ci_for_head")
    store = args.store or os.path.join(os.path.realpath(pwd.getpwuid(os.geteuid()).pw_dir), ".playbook-heavy")
    take("heavy_queue", lambda: read_store(store, n))
    queue = result["heavy_queue"]
    if queue.get("state") == "hold":
        divergences.append("heavy queue is on hold")
    if queue.get("state") == "open_runs":
        divergences.append("heavy run record without a recorded end")
    rp_path = args.resume_point or os.path.join(top, "RESUME_POINT.md")
    take("resume_point", lambda: read_resume_point(rp_path, head.get("sha"), top, t))
    rp = result["resume_point"]
    if rp.get("present"):
        if rp.get("relation") == "unknown":
            unknowns.append("resume_point")
        elif rp.get("relation") != "equal":
            divergences.append(f"resume point records {rp.get('recorded_sha')}, which is {rp.get('relation')} against HEAD")
    result["divergences"] = divergences
    result["unknown"] = sorted(set(unknowns))
    result["verdict"] = "divergent" if divergences else "unknown" if unknowns else "consistent"
    return result


def render(result):
    """A JSON object with one key per line, so the answer stays short however many entries it lists."""
    rows = [f"  {json.dumps(k)}: {json.dumps(v, separators=(', ', ': '))}" for k, v in result.items()]
    return "{\n" + ",\n".join(rows) + "\n}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--resume-point")
    ap.add_argument("--store")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--max-entries", type=int, default=5)
    args = ap.parse_args(argv)
    if not (0 < args.timeout < 3600) or not (1 <= args.max_entries <= 20):
        ap.error("--timeout must be between 0 and 3600 and --max-entries between 1 and 20")
    try:
        result = gather(args)
    except Damaged as exc:
        print(render({"self_attested_only": True, "verdict": "error", "error": str(exc)}))
        return 2
    print(render(result))
    return {"consistent": 0}.get(result["verdict"], 1)


if __name__ == "__main__":
    sys.exit(main())
