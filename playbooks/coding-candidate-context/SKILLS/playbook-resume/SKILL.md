---
name: playbook-resume
description: Use when resuming a session, after compaction or a host restart, or at session start, to reconcile Git, board, processes, CI and leftover copies with the saved resume point.
---

# Resume and reconcile

Paths are relative to the installed Coding playbook. Each step names its source in v6.11. A resume point is a hint, never a pass.

1. Read the short capabilities register and the memory index, then the resume point. Source: OPERATIONS/DURABLE_MEMORY.md, paragraph 2, and TEMPLATES/RESUME_POINT.md.
2. Reconcile Git, worktrees, the board, live workers and process IDs, test jobs, open PRs, CI, deployment and lifetime budgets with what the resume point says. Source: AGENTS/lead.md, paragraph 2 (At boot/resume).
3. Check that the SHA and tree recorded in the resume point still match the real ones. If they differ, discard the old evidence and recheck. Source: OPERATIONS/AGENT_TEAM_CONVENTIONS.md, conventions 3 and 8.
4. Look at what `heavy_run.py` says a crash left. Only after looking, close an ended record with `--accept RUNID --who NAME`. A program never removes what a run left. Source: OPERATIONS/DISK.md, point 4 under Where the bytes come from.
5. List the copies this project made (worktrees, verification checkouts, build output, images) and end every copy whose task has ended. Compare the rest with the temp space budget in the setup record. Source: OPERATIONS/DISK.md, last paragraph.
6. Never undo state on a shared worktree with git reset, checkout, restore or stash. Source: ROUTES/EXISTING_SOFT.md, Specific failure modes.
7. After a full host restart also use `TEMPLATES/HOST_REBOOT_RESUME_NOTE.md` and follow `OPERATIONS/HOST_REBOOT_AND_RESUME.md`. Do not infer a safe resume from a tmux session alone. Source: TEMPLATES/RESUME_POINT.md, last paragraph.
8. Check finished background jobs, stalled suites, unread notifications and pending merges, and prevent duplicate writers. Source: OPERATIONS/AGENT_TEAM_CONVENTIONS.md, conventions 2 and 9; CORE_RULES.md, rule 9.
9. Before asking the owner for anything, check the delegated capabilities and budget. Raise only a specific blocker and keep other ready work moving. Source: AGENTS/lead.md, paragraph 2.
10. Write the next safe action to the resume point, and persist the card ID, frozen SHA and tree, open findings and pending job IDs. Source: OPERATIONS/DURABLE_MEMORY.md, paragraph 2.
