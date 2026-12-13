---
name: playbook-lessons
description: Use when a material failure, escaped defect, repeated flaky test, costly CI pattern or near miss needs a lesson recorded, or when running the weekly lessons review.
---

# Lessons loop

Paths are relative to the installed Coding playbook. Each step names its source in v6.11.

1. Record the lesson on the existing board, or in one project `LESSONS.md`. Link incidents and task IDs instead of copying them. Use `TEMPLATES/LESSON_ENTRY.md` only for a meaningful entry. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, Record one lesson, not every observation.
2. Include evidence, impact, hypothesis versus confirmed cause, the smallest plausible change, a falsifiable measure, owner, scope, tier, cost limit, rollback and follow-up date. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, Record one lesson, paragraph 3.
3. Observe: gather the original output, requirement, revisions, logs and cost. If evidence is missing, say UNVERIFIED. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, improvement loop, item 1.
4. Analyse: separate symptom from root cause, and have the DA try to disprove the diagnosis. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, improvement loop, item 2.
5. Prioritise the smallest reversible change, at most two experiments a week. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, improvement loop item 3, and Cadence without constant token burn.
6. Experiment within a time, cost and attempt limit set beforehand, keeping a baseline and negative tests. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, improvement loop, item 4.
7. Verify with an independent reviewer against the agreed measure, then keep, revert or queue more evidence. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, improvement loop, items 5 and 6.
8. For a repeated defect, add a test, lint rule, hook or threshold that fails on the old problem, with a passing control, or write down why none is suitable. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, Convert recurring failures into guards.
9. Never promote a lesson into protected CI, release policy, spend, secret access or permissions on the agent's own authority. These changes are T1. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, Authority and safety boundaries.
10. If no durable scheduler exists, label the cadence NOT AUTOMATED on the board. Source: OPERATIONS/LESSONS_AND_IMPROVEMENT.md, Cadence without constant token burn.
