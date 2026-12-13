---
name: playbook-release
description: Use when a verified change is about to be merged, deployed or released, when choosing or checking the release profile, or when writing release notes and read-back evidence.
---

# Release

Paths are relative to the installed Coding playbook. Each step names its source in v6.11.

1. Use release profile protected_ci unless an externally authenticated, active owner decision applies lead_held_keys_accepted. A file an agent can edit never switches the profile. Source: START_HERE.md, Before the first real release, and OPERATIONS/ELEVATED_MODE.md.
2. Before labelling auto-release ENFORCED, check that the target branch has required checks no agent can bypass, a trusted controller checks tier and proof, no agent can edit the controller or reach production credentials, and secrets stay outside the coding identity. Source: PLAYBOOK.md section 12, first list.
3. Choose the enforcement pattern with its limits: a required workflow from a protected repository, the base-only check, or the demonstration workflow. Only the first two are candidates for a real gate. Source: CONTROL/RELEASE_ENFORCEMENT.md, Three patterns.
4. Elevated mode never becomes RELEASE_ENFORCED. It needs an owner decision recorded outside agent-writable files, eligible low-sensitivity data, unchanged tests, a base-controlled risk check, read-back and rollback. Source: OPERATIONS/ELEVATED_MODE.md, Eligibility and non-negotiable prerequisites.
5. Confirm the tier evidence is exact-tree and current, CI and scans actually passed, and no critical DA finding is open or waived. Merge only through a PR with required checks, never directly or as an admin bypass. Source: PLAYBOOK.md section 6, step 6, and CORE_RULES.md, rule 10.
6. Deploy only the approved revision. Read back the deployed SHA and tree and run smoke and health checks. Keep rollback ready. Source: PLAYBOOK.md section 6, step 6, and OPERATIONS/ELEVATED_MODE.md, fifth bullet.
7. Write the release note from evidence: identifier, UTC time once deployed, environment, exact SHA or build, previous version, user-visible changes and known limits. Use `TEMPLATES/PRODUCT_RELEASE_NOTES.md`. Source: OPERATIONS/RELEASE_NOTES.md, items 1 and 2.
8. Keep the internal deployment record apart from the sanitised customer summary. Publish the final note only after trusted read-back. Source: OPERATIONS/RELEASE_NOTES.md, items 3 and 5.
9. Never issue a success note for a failed, partial or blocked rollout. Record a separate factual outcome and correct earlier notes after a rollback. Source: OPERATIONS/RELEASE_NOTES.md, item 6.
10. Mark the task VERIFIED only with evidence and, when a release is claimed, an observed deployment. Source: PLAYBOOK.md section 6, step 7.
