---
name: playbook-route-new-soft
description: Use when starting a new product, service or substantial independent module with no existing behaviour worth preserving, and you need the brief-before-code route of the Coding playbook.
---

# New Soft route

Paths are relative to the installed Coding playbook. Each step names its source in v6.11; open the source only when a step is unclear.

1. Confirm this is a new product or module. For existing behaviour use skill playbook-route-existing-soft. Source: ROUTES/NEW_SOFT.md, When to use.
2. Recover the owner's idea, use cases, constraints and existing decisions. Draft `TEMPLATES/PRODUCT_BRIEF.md` only for missing requirements. Keep observable WHAT and WHY apart from HOW, and mark facts, assumptions, negative cases and non-goals. Source: ROUTES/NEW_SOFT.md, Foundation stage, item 1.
3. Have the DA challenge the brief before any implementation, and write an objections log with evidence and options. Source: ROUTES/NEW_SOFT.md, Foundation stage, item 2.
4. Refine the brief. Ask for one concise ratification only when new product direction needs it; reuse an existing trusted mandate instead of a new approval ritual. Source: ROUTES/NEW_SOFT.md, Foundation stage, item 3.
5. Choose the technical HOW only after intent is clear. Propose the minimum viable foundation and dependency graph, and have the DA challenge it before high-risk coding. Source: ROUTES/NEW_SOFT.md, Foundation stage, item 4.
6. Write lean work items with measurable acceptance criteria, negative cases and the required independent proofs, and select the strictest tier. For substantial or ambiguous work derive `TEMPLATES/FEATURE_SPEC.md`; otherwise put it in the task card. Source: ROUTES/NEW_SOFT.md, Foundation stage, item 5.
7. Build a usable vertical slice early, test first for risky behaviour, and compare each slice with the accepted outcomes, not only with the implementer's tests. Add bounded gap tasks for missed requirements. Source: ROUTES/NEW_SOFT.md, Build and release, first bullet.
8. Use one writer per worktree and remove it when the task closes. The lead may freeze commits but does not implement what it will approve. Source: ROUTES/NEW_SOFT.md, Build and release, second bullet.
9. Review by tier: T1 gets a distinct DA and verifier and protected CI, T2 one combined independent reviewer and required CI, T3 a light check. Then use skill playbook-freeze-and-verify. Source: ROUTES/NEW_SOFT.md, Build and release, third bullet.
10. For UI tasks keep only the last run's screenshots and those a finding cites, and check navigation, accessibility, responsiveness and error paths in a real browser. Source: ROUTES/NEW_SOFT.md, Build and release, fourth bullet.
11. Release only through the trusted protected pipeline, then confirm the shipped revision, smoke checks, monitoring and rollback. Use skill playbook-release. Source: ROUTES/NEW_SOFT.md, Build and release, fifth bullet.
12. From the first vertical slice, inventory hosted CI, browser shards, previews, storage and AI APIs, and get one owner-approved cycle envelope before the unattended loop. Source: ROUTES/NEW_SOFT.md, Resource budget from the first vertical slice.
13. Done means: works against the original criteria and negative tests, evidence pinned to the exact tree, findings resolved, release verified if claimed, task agents retired. Source: ROUTES/NEW_SOFT.md, Done.
