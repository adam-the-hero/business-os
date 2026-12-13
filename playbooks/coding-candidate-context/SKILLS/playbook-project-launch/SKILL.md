---
name: playbook-project-launch
description: Use when a person is setting up a new project or adopting the Coding playbook and starts this one-time checklist with /playbook-project-launch.
disable-model-invocation: true
---

# Project launch

Started by a person, once per project. Paths are relative to the installed Coding playbook. Each step names its source in v6.11. This is a setup checklist, not a task board.

1. Classify the project as NEW_SOFT, EXISTING_SOFT or CONFIG_AS_CODE, and read existing state before overwriting anything. Source: START_HERE.md, First hour, step 1.
2. Recover delegated authority from the trusted mandate and `TEMPLATES/CAPABILITIES_TEMPLATE.md` before asking for any access. Source: START_HERE.md, First hour, step 2.
3. For a new project follow `BOOTSTRAP/FIRST_HOUR.md`: the ten decisions with safe defaults and the day-one minimum. Source: BOOTSTRAP/FIRST_HOUR.md, Ten decisions and Day-one minimum.
4. Bundle the owner and company administrator items into one owner action request: legal entity, mandate and spend envelope, technology profile, repositories, provider onboarding, secrets store and recovery contact. Never ask for raw keys in chat. Source: BOOTSTRAP/PROJECT_LAUNCH.md, One-time owner / company administrator setup.
5. Do the agent setup work once permission exists: preflight, assurance, quality baseline, reuse, repository and instruction files, machine, environments, access inventory, security paths and coverage, financial controls, CI and release, continuity. Source: BOOTSTRAP/PROJECT_LAUNCH.md, Agents' setup work once permission exists.
6. Create the project `CLAUDE.md` and `AGENTS.md` from the templates, with exact commands, and install the skills as `SKILLS/INSTALL.md` describes. Source: BOOTSTRAP/PROJECT_LAUNCH.md, Repo and instructions item, and START_HERE.md, First hour, step 3.
7. Report status on the ladder DISCOVERY, READY_TO_BUILD, READY_TO_RELEASE_STAGING, READY_TO_RELEASE_PRODUCTION, each backed by evidence. Source: BOOTSTRAP/PROJECT_LAUNCH.md, Status ladder.
8. Prove acceptance on a harmless change: build, test, protected merge, deploy, smoke, rollback readiness, monitoring, one forced failure, one revoked credential and one budget alert. Source: BOOTSTRAP/PROJECT_LAUNCH.md, Agents' setup work, Acceptance item.
9. Leave behind one setup record from `TEMPLATES/PROJECT_SETUP_RECORD.json`. Source: BOOTSTRAP/PROJECT_LAUNCH.md, The one artefact agents must leave behind.
10. Before the first real release, finish the items in START_HERE.md under Before the first real release or 24/7 autonomy claim. Source: START_HERE.md, Before the first real release.
