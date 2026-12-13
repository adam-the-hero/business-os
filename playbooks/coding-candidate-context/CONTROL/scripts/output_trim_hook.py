#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Bash: send a plain test-runner command through test_digest.py.

Reads one hook event as JSON on stdin and, only when the command is a single simple call of a runner listed in a
JSON file, answers with an `updatedInput` whose command runs the same argument list through test_digest.py. That
script keeps the exit code, writes the full log to a file and prints a short digest, so a failing run still fails
and its code is not hidden. This replaces the `| tail` filter of the Claude Code costs page, which hides the code
(playbook convention 7).

    output_trim_hook.py [--config FILE]       (default: output_trim_runners.json beside this script's examples folder, or
                                               $OUTPUT_TRIM_CONFIG)

This is a convenience hook, NOT a security control. It never allows, denies or asks: it returns no
permissionDecision, so Claude Code checks the rewritten command against your permission rules as it would any
command. Anything it does not recognise, and every failure of its own (damaged event, damaged or missing config, a
digest script it cannot find), lets the command through UNCHANGED with exit 0. It is no guard: pretool_guard.py is.

What it rewrites: the command must be one simple command line. It is left alone when it holds any of
| & ; < > ( ) ` $ \\ * ? [ ] { } ~ ! # or a newline or carriage return anywhere (pipes, lists, redirects,
substitutions, globs, comments); when it already runs heavy_run.py or test_digest.py; when the tool call asks
for a background run; when the tool is not Bash. The command must start with the words of one configured runner,
as whole words, so VAR=value before the runner, or a runner inside another command, is never touched.

Requires Claude Code with PreToolUse `updatedInput` (in the changelog since 2.0.10); 2.1.326 or later is advised
when several hooks answer one call. Python 3.9 or later, standard library only; no subprocess.
"""
from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

REFUSE = set("|&;<>()`$\\*?[]{}~!#\n\r")
WRAPPERS = {"heavy_run.py", "test_digest.py"}
DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "examples" / "output_trim_runners.json"
MAX_TIMEOUT = 86400


def load_config(path):
    """Returns (runners, digest path, default timeout). Raises ValueError when the file is not usable."""
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    if not isinstance(cfg, dict):
        raise ValueError("config is not an object")
    runners = cfg.get("runners")
    if not isinstance(runners, list) or not runners:
        raise ValueError("config has no runners")
    parsed = []
    for r in runners:
        match = r.get("match") if isinstance(r, dict) else None
        if not isinstance(match, list) or not match or not all(isinstance(w, str) and w for w in match):
            raise ValueError("a runner has no match list of words")
        parsed.append(match)
    digest = cfg.get("digest")
    if not isinstance(digest, str) or not digest:
        raise ValueError("config has no digest path")
    timeout = cfg.get("default_timeout_seconds", 110)
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not 0 < timeout <= MAX_TIMEOUT:
        raise ValueError("default_timeout_seconds is not a number from 0 to 86400")
    return parsed, digest, timeout


def resolve_digest(path, event):
    base = os.environ.get("CLAUDE_PROJECT_DIR") or (event.get("cwd") if isinstance(event.get("cwd"), str) else "")
    expanded = path.replace("${CLAUDE_PROJECT_DIR}", base)
    if "${" in expanded or not os.path.isabs(expanded) or not os.path.isfile(expanded):
        raise ValueError("digest script not found")
    return expanded


def words_of(command):
    """The words of a simple command line, or None when it is not one."""
    if not isinstance(command, str) or not command.strip() or REFUSE & set(command):
        return None
    try:
        words = shlex.split(command, posix=True)
    except ValueError:
        return None
    return words or None


def rewrite(event, runners, digest, default_timeout):
    """The new Bash input as a dict, or None to leave the call alone."""
    if event.get("tool_name") != "Bash" or not isinstance(event.get("tool_input"), dict):
        return None
    tool_input = event["tool_input"]
    if tool_input.get("run_in_background"):
        return None
    words = words_of(tool_input.get("command"))
    if words is None:
        return None
    if any(os.path.basename(w) in WRAPPERS for w in words):
        return None
    if not any(words[: len(m)] == m for m in runners):
        return None
    seconds = default_timeout
    given = tool_input.get("timeout")
    if isinstance(given, (int, float)) and not isinstance(given, bool) and given > 0:
        seconds = max(1.0, given / 1000.0 - 5.0)      # end before the Bash tool's own limit does
    new = dict(tool_input)
    new["command"] = " ".join(["python3", "-I", shlex.quote(digest), "--timeout", f"{seconds:g}", "--"] + [shlex.quote(w) for w in words])
    return new


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    config = os.environ.get("OUTPUT_TRIM_CONFIG") or str(DEFAULT_CONFIG)
    if argv[:1] == ["--config"] and len(argv) == 2:
        config = argv[1]
    elif argv:
        print("usage: output_trim_hook.py [--config FILE]", file=sys.stderr)
        return 0
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict):
            raise ValueError("event is not an object")
        runners, digest, timeout = load_config(config)
        new = rewrite(event, runners, resolve_digest(digest, event), timeout)
    except (ValueError, OSError, UnicodeDecodeError) as exc:
        print(f"output_trim_hook: passing the command through unchanged: {exc}", file=sys.stderr)
        return 0
    if new is not None:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": new}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
