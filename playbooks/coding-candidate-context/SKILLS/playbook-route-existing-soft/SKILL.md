---
name: playbook-route-existing-soft
description: Use when changing, fixing, auditing or remediating an existing application whose behaviour and data must be preserved, and you need the scoped-change or audit route of the Coding playbook.
---

# Existing Soft route

Paths are relative to the installed Coding playbook. Each step names its source in v6.11.

1. Choose the scale. A fast scoped change is the normal route for an in-mandate task; a broad audit only when scope justifies it. Source: ROUTES/EXISTING_SOFT.md, opening and the two section titles.
2. Record the baseline commit and uncommitted work. Inspect only the affected paths, interfaces, tests and downstream consumers. Source: ROUTES/EXISTING_SOFT.md, Fast scoped change, item 1.
3. Write the symptom, the intended observable behaviour and a negative regression case in the task card. Use a linked feature spec only for material new behaviour. Source: ROUTES/EXISTING_SOFT.md, Fast scoped change, item 2.
4. Assign the tier from impact, not file count, and characterise intended behaviour before a behaviour-risk change. Source: ROUTES/EXISTING_SOFT.md, Fast scoped change, item 3.
5. Implement the smallest fix with regression and negative proof, then freeze and review by tier with skill playbook-freeze-and-verify. Source: ROUTES/EXISTING_SOFT.md, Fast scoped change, item 4.
6. Release through the existing protected pipeline within standing authority and check the real deployment, using skill playbook-release. Source: ROUTES/EXISTING_SOFT.md, Fast scoped change, item 5.
7. For a broad audit, work in four phases. A: read-only evidence, no production changes. B: triage Fix now, Defer or Accept and ask one scope decision only if intent or blast radius is outside authority. C: scoped repair. D: independent acceptance and actual release. Source: ROUTES/EXISTING_SOFT.md, Broad audit/remediation, Phases A to D.
8. Before undoing any probe, running a pipe, trusting a fixture or reusing pre-rebase evidence, read the section Specific failure modes. It forbids git reset, checkout, restore and stash on a shared worktree, and hidden exit codes. Source: ROUTES/EXISTING_SOFT.md, Specific failure modes.
9. Before raising automation, audit today's workflow triggers, matrix legs, reruns and billable minutes. Existing spend is not invisible authority. Source: ROUTES/EXISTING_SOFT.md, Existing recurring spend is not invisible authority.
