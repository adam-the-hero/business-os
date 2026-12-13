---
name: playbook-resume
description: Use when resuming a session, after compaction or a host restart, or at session start, to reconcile Git, board, processes, CI and leftover copies with the saved resume point.
allowed-tools:
  - Bash(python3 -I "${CLAUDE_SKILL_DIR}/scripts/resume_reconcile.py" *)
---

# Resume and reconcile

Paths are relative to the installed Coding playbook. Each step names its source in v6.11. A resume point is a hint, never a pass.

1. Read the short capabilities register and the memory index, then the resume point. Source: OPERATIONS/DURABLE_MEMORY.md, paragraph 2, and TEMPLATES/RESUME_POINT.md.
2. Run `python3 -I "${CLAUDE_SKILL_DIR}/scripts/resume_reconcile.py" --repo .` and read its short JSON: branch, HEAD, status counts, worktrees, open PRs, CI for HEAD, the heavy-job store, and whether the SHA in the resume point is HEAD. Exit 0 is consistent; 1 is divergent or unknown; 2 is an error. Unknown is never a pass: read that part by hand. The output is self-attested and the script changes nothing. Source: AGENTS/lead.md, paragraph 2 (At boot/resume).
3. Reconcile by hand what the script does not read: the board, live workers and process IDs, running test jobs, deployment and lifetime budgets. Source: AGENTS/lead.md, paragraph 2 (At boot/resume).
4. If the recorded SHA is not HEAD, discard the old evidence and recheck on the new tree. Source: OPERATIONS/AGENT_TEAM_CONVENTIONS.md, conventions 3 and 8.
5. Look at what `heavy_run.py` says a crash left. Only after looking, close an ended record with `--accept RUNID --who NAME`. A program never removes what a run left. Source: OPERATIONS/DISK.md, point 4 under Where the bytes come from.
6. List the copies this project made (worktrees, verification checkouts, build output, images) and end every copy whose task has ended. Compare the rest with the temp space budget in the setup record. Source: OPERATIONS/DISK.md, last paragraph.
7. Never undo state on a shared worktree with git reset, checkout, restore or stash. Source: ROUTES/EXISTING_SOFT.md, Specific failure modes.
8. After a full host restart also use `TEMPLATES/HOST_REBOOT_RESUME_NOTE.md` and follow `OPERATIONS/HOST_REBOOT_AND_RESUME.md`. Do not infer a safe resume from a tmux session alone. Source: TEMPLATES/RESUME_POINT.md, last paragraph.
9. Check finished background jobs, stalled suites, unread notifications and pending merges, and prevent duplicate writers. Source: OPERATIONS/AGENT_TEAM_CONVENTIONS.md, conventions 2 and 9; CORE_RULES.md, rule 9.
10. Before asking the owner for anything, check the delegated capabilities and budget. Raise only a specific blocker and keep other ready work moving. Source: AGENTS/lead.md, paragraph 2.
11. Write the next safe action to the resume point, and persist the card ID, frozen SHA and tree, open findings and pending job IDs. Source: OPERATIONS/DURABLE_MEMORY.md, paragraph 2.
