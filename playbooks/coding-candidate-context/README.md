# Coding context candidate: rules that survive compaction, procedures as skills

**Candidate: not released, not certified.** Published for review only. Everything in this folder is outside the released Coding v6.11 in [playbooks/coding](../coding/START_HERE.md), which is unchanged and keeps its pin in `releases.json`. Nothing here grants authority. At release, the files named under "Next-release follow-ups" replace or extend their v6.11 counterparts, with the changelog, manifest and version bump.

Goal: better context engineering for Claude Code. In v6.11 the rules that must apply on every turn reach the model through a Read call, so they leave the context when it is compacted; the playbook ships no skills; and nothing limits how much test output enters the context.

This folder has no manifest, like the 6.12 candidate, so `scripts/check_candidate.py` reports "nothing to verify" for it. Adding a manifest would also change a protected test that counts candidates with manifests. Its own tests run with the command under "Checks".

## Evidence levels

Each change below says what it has. SPECIFIED: written down and reviewed against the documentation. TESTED LOCALLY: an offline test fails without the change. Nothing is INTEGRATED, EXTERNALLY ENFORCED or OBSERVED IN OPERATION. No change here has a measured effect on token use; the only numbers are static file sizes in bytes.

## Change A: a CLAUDE.md template that survives compaction

Problem. v6.11 `TEMPLATES/CLAUDE.md` tells the agent to read `AGENTS.md` and `CORE_RULES.md`. Per the Claude Code documentation, when a `CLAUDE.md` exists Claude Code does not load `AGENTS.md` by itself, and after compaction it reloads only the project-root `CLAUDE.md` (and files it imports) from disk. Rules loaded with the Read tool are summarised away.

Change. [TEMPLATES/CLAUDE.md](TEMPLATES/CLAUDE.md) is at most 60 lines and:

- imports `AGENTS.md` with an `@` import on its own line instead of an instruction to read it;
- carries ten rules for every turn, each at most two lines, derived from the 16 rules of `CORE_RULES.md` without changing their meaning;
- points to skills (change B) where v6.11 says "read X on setup";
- has a `Compact instructions` section naming what to keep when compacting: the current card ID, the frozen SHA and tree, open findings, real exit codes and the next safe action;
- keeps the project placeholders of the v6.11 template.

Evidence: TESTED LOCALLY (`tests/test_claude_md.py`: shape and mapping checks with negative fixtures). The compaction behaviour is SPECIFIED from the documentation; no live session was observed.

### Where each core rule lives

Every rule of v6.11 `CORE_RULES.md` and the place it lives in this candidate. "Skill" and "hook" entries arrive with changes B, C and D.

| Rule | Subject | Where it lives now |
|---|---|---|
| 1 | Goal | `CLAUDE.md` rule 1 (mandate and authority), the project placeholders; full text in `CORE_RULES.md` |
| 2 | Authority | `CLAUDE.md` rule 1 |
| 3 | Roles | `CLAUDE.md` rule 2; role profiles stay subagent files in `AGENTS/` |
| 4 | Intent | `CLAUDE.md` rule 5; skills `playbook-route-new-soft`, `playbook-route-existing-soft`, `playbook-route-config-as-code` |
| 5 | Risk tiers | `CLAUDE.md` rule 3; skill `playbook-freeze-and-verify` |
| 6 | Evidence | `CLAUDE.md` rules 4 and 5; skill `playbook-freeze-and-verify` |
| 7 | Execution | `CLAUDE.md` rules 4 and 5; skills `playbook-route-*` and `playbook-freeze-and-verify` |
| 8 | Throughput | `Compact instructions` in `CLAUDE.md`; `OPERATIONS/CONTEXT_BUDGET.md` (change D); skill `playbook-resume` |
| 9 | Reliability and disk | `CLAUDE.md` rule 9; skill `playbook-resume`; `heavy_run.py` as before |
| 10 | Release | `CLAUDE.md` rule 6; skill `playbook-release` |
| 11 | Credentials | `CLAUDE.md` rule 7; `pretool_guard.py` hook as before |
| 12 | Exceptions | `CLAUDE.md` rule 1 |
| 13 | Cost | `CLAUDE.md` rule 8 |
| 14 | Cybersecurity | `CLAUDE.md` rule 10; `SECURITY/CONTINUOUS_SECURITY.md` on demand |
| 15 | Bootstrap | skill `playbook-project-launch` (started by a person); `BOOTSTRAP/` on demand |
| 16 | Lessons learnt | skill `playbook-lessons`; `OPERATIONS/LESSONS_AND_IMPROVEMENT.md` on demand |

`CORE_RULES.md` itself is unchanged and stays the full statement. Where this candidate shortens a rule, the long text still governs.

### What moved out of the v6.11 CLAUDE.md template

| v6.11 paragraph | Now |
|---|---|
| Start here: read `AGENTS.md`, `CORE_RULES.md`, a route | `@` import of `AGENTS.md`; route skills |
| Role contract: capabilities register, memory index, resume point at session start | skill `playbook-resume` |
| Role contract: reversible choices, backlog for new ideas, one precise owner question | `CLAUDE.md` rule 1; route skills |
| Runtime and learning: disk, agent contexts, conventions, lessons | `CLAUDE.md` rule 9; `playbook-resume`; `playbook-lessons` |
| Delivery profile: release mode, AI data policy, ask-first, unattended cycle | `CLAUDE.md` rules 1, 6 and 7; `playbook-release` |
| Project-specific pointers | kept |

## Next-release follow-ups (Coding v6.12)

These change released Coding playbook text, so they wait for the release and are listed here, not applied:

- `TEMPLATES/CLAUDE.md` is replaced by the template in this folder.
- `START_HERE.md`, first hour, step 3: "Create a short root `TEMPLATES/CLAUDE.md` and `TEMPLATES/AGENTS.md`" gains one sentence: the project `CLAUDE.md` imports `AGENTS.md` with `@AGENTS.md`.
- `START_HERE.md`, first hour, step 4: "Read `CORE_RULES.md`, `PLAYBOOK.md` and one `ROUTES/` file" names the route skills of change B.

## Limits

- The rules are a shortened restatement. A reader who needs the exact wording still reads `CORE_RULES.md`.
- Imports are expanded at launch and count toward context. The import brings the whole `AGENTS.md` in, so a long `AGENTS.md` costs on every turn. The documentation recommends staying under 200 lines per `CLAUDE.md`.
- Claude Code reads an `@` import in a `CLAUDE.md` even where the path appears in prose, unless it is in backticks. Keep other mentions of the file in backticks.
- Reading `AGENTS.md` without an import needs Claude Code 2.1.277 or later; the import works without that.
- Other agents read their own instruction file. See "Using another agent" in the repository `AGENTS.md`.

## Facts relied on

Read on 2026-12-11 from code.claude.com/docs/en (memory, skills, hooks, costs, context-window, changelog pages). The changelog page then listed 2.1.345 (10 December 2026) as the latest release; the local CLI was 2.1.300. The documentation differs from the task brief in these places: hooks that match the same event run in parallel (so there is no "guard first" ordering); the skill description limit is 1,536 characters combined with `when_to_use`; imports stop at four hops; a `Compact instructions` heading is documented as a CLAUDE.md feature in the costs page. Later changes add to this list.

## Checks

From this folder: `python3 -I -B -m unittest discover -s tests`. The repository's own checks (`python3 -I scripts/validate.py`, `python3 -I -m unittest discover -s tests`, `python3 -I scripts/check_candidate.py --all`) must still pass. A wrapper in the repository `tests/` folder that runs this suite in CI is a protected file and is proposed in the issue, not added here.
