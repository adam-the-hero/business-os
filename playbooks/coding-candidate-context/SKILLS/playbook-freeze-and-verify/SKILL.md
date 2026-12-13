---
name: playbook-freeze-and-verify
description: Use when a change is ready to freeze, when proving it with tests and independent review, or when choosing reviewer roles for a risk tier. Covers freeze, proof, exit codes, repair rounds and rechecks.
---

# Freeze and verify

Paths are relative to the installed Coding playbook. Each step names its source in v6.11.

1. Confirm the tier from impact. T1: DA before code, a separate verifier, protected full checks. T2: one fresh combined independent reviewer plus required tests. T3: deterministic checks and lead inspection. Unknown risk escalates; split commits never lower it. Source: PLAYBOOK.md section 4, tier table.
2. Check the writer's manifest against the actual changed tree, then freeze a commit or an immutable tree ID. No background agent may write to the verified checkout. Source: PLAYBOOK.md section 6, step 3.
3. Give the verifier the original task and the diff with direct Git access, not a lead-curated summary. For T1 the verifier must not be the implementer or the fixer of its own findings. Source: PLAYBOOK.md section 4, paragraph after the table.
4. Pick the role file for each reviewer: `AGENTS/independent-verifier.md` for T1, `AGENTS/combined-reviewer.md` for T2, `AGENTS/devils-advocate.md` for the standing DA, `AGENTS/ux-reviewer.md` for UI work. Source: AGENTS/lead.md and PLAYBOOK.md section 7.
5. Activate the DA at a new brief, a T1 plan, new architecture, a tier or scope escalation, repeated verifier failures, a security event or a suspicious change to the gate itself. Source: PLAYBOOK.md section 7.
6. Run the minimum relevant unit, static and security tests plus the negative cases. Capture the real exit code of every command: use pipefail or separate captured statuses, never a test piped into tail. Source: OPERATIONS/AGENT_TEAM_CONVENTIONS.md, convention 7.
7. Prove each test can fail: show that a mutation changed bytes, that a negative search can find a planted positive, and that a fixture is not empty. Source: PLAYBOOK.md section 6, practical proof traps, and convention 6 in OPERATIONS/AGENT_TEAM_CONVENTIONS.md.
8. Attach the exact SHA and tree and the real exit codes to every PASS. A changed tree needs a recheck. After a rebase, dependency or lockfile change, rerun the affected checks on the bytes being released. Source: CORE_RULES.md, rule 6, and OPERATIONS/AGENT_TEAM_CONVENTIONS.md, convention 8.
9. Compare frozen behaviour with the original accepted outcomes. Add bounded gap tasks for gaps; do not rewrite the specification. Source: PLAYBOOK.md section 6, step 5.
10. Reuse the same verifier through repair rounds of one task, re-read its durable findings after compaction, and check the new changed bytes. Retire it when the task ends. Source: OPERATIONS/AGENT_TEAM_CONVENTIONS.md, convention 5.
11. Allow no more than two identical retries without a changed diagnosis. Source: OPERATIONS/AGENT_TEAM_CONVENTIONS.md, convention 10.
12. A message-only rewording with an identical tree may reuse verification if both tree IDs are recorded and the external check still accepts it. Source: PLAYBOOK.md section 6, paragraph after step 7.
13. Report limit reached, paused and blocked as such, never as verified. A reviewer writes findings only in its assigned folder, with tested role hooks. Source: CORE_RULES.md, rule 7, and CONTROL/REVIEWER_WRITE_FENCE.md.
