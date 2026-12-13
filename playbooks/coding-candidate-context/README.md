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

## Change B: procedures as skills

Problem. v6.11 has 57 Markdown files and no descriptions that let the model choose the right one, and the lead reads the whole of `PLAYBOOK.md` (about 48 KB) at the start.

Change. [SKILLS](SKILLS) holds eight skills, to be copied into a project's `.claude/skills/` ([SKILLS/INSTALL.md](SKILLS/INSTALL.md) says how, how to place them in a monorepo and how to check they load):

| Skill | Covers |
|---|---|
| `playbook-route-new-soft` | `ROUTES/NEW_SOFT.md` |
| `playbook-route-existing-soft` | `ROUTES/EXISTING_SOFT.md` |
| `playbook-route-config-as-code` | `ROUTES/CONFIG_AS_CODE.md` |
| `playbook-freeze-and-verify` | freeze, proof, exit codes, reviewer roles by tier (`PLAYBOOK.md` sections 4, 6 and 7, the team conventions) |
| `playbook-resume` | session start and resume after compaction or restart (`DURABLE_MEMORY.md`, `DISK.md`, `AGENTS/lead.md`) |
| `playbook-release` | release profiles, enforcement limits, read-back, release notes |
| `playbook-lessons` | the lessons loop |
| `playbook-project-launch` | one-time setup, started by a person: `disable-model-invocation: true` |

Each `SKILL.md` has a `name` equal to its folder name and a `description` that starts with "Use when". The body is a numbered procedure of at most 150 lines, with no reasoning, and every step ends with its source in v6.11 (file and section). The skills point to the long documents by path and do not copy them. Roles stay subagent files in `AGENTS/`; there is no skill per role. No skill for CI cost or security is included: the material has no procedure that stands apart from `PLAYBOOK.md` sections 10 and 11 and `SECURITY/CONTINUOUS_SECURITY.md`, which the release and launch skills already cite.

Evidence: TESTED LOCALLY (`tests/test_skills.py`: frontmatter, name against folder, length limits, every referenced file exists, a source on every step; each rule has a negative fixture). That Claude Code loads them, picks the right one from a description, and re-attaches them after compaction is SPECIFIED from the documentation only.

### Static size of the start reading

`tools/context_budget.py` adds up file sizes in bytes. It is not token use and not measured consumption. Before: `START_HERE.md`, `CORE_RULES.md`, `PLAYBOOK.md`, one route, `TEMPLATES/CLAUDE.md`, `TEMPLATES/AGENTS.md` and `AGENTS/lead.md` of v6.11. After: this candidate's `TEMPLATES/CLAUDE.md`, the released `TEMPLATES/AGENTS.md`, and the name and description of every skill (all eight counted, although one is not offered to the model).

| Route | Before (bytes) | After (bytes) |
|---|---|---|
| NEW_SOFT | 78280 | 10026 |
| EXISTING_SOFT | 78438 | 10026 |
| CONFIG_AS_CODE | 77168 | 10026 |

Read this table with care. The after figure leaves out everything that is read later on demand: a skill body when it is invoked, and the long documents a skill points to. `AGENTS/lead.md` is not in the after figure because its start-up duties moved to `CLAUDE.md` and the resume skill; the file itself is unchanged. A byte is not a token, a model can read more or fewer files than listed, and no run was measured. Do not read the gap as a saving. `tests/test_context_budget.py` fails when this table is out of date; regenerate it with `python3 -I tools/context_budget.py --route NAME`.

## Change C: Python scripts inside skills

Problem. At each resume the lead makes a dozen tool calls, and full test logs enter the context. A script bundled with a skill is executed, and only its output enters the context (skills documentation: "executed, not loaded").

Change. Three scripts, called through `${CLAUDE_SKILL_DIR}` and pre-approved in the skill's `allowed-tools` (exactly that command, with arguments, nothing broader):

- `playbook-resume/scripts/resume_reconcile.py`: one short JSON with branch, HEAD (SHA and tree), `git status` counts and first entries, worktrees, open PRs, CI for HEAD (through `gh`), the heavy-job store, and whether the SHA in `RESUME_POINT.md` is HEAD. Exit 0 consistent, 1 divergent or unknown, 2 error. Without `gh`, or when it fails, a reading is `unknown`, never an empty list; damaged `gh` JSON is an error. `heavy_run.py` has no read-only status command (checked in the code of v6.11 and of the 6.12 candidate), so the script reads the store files itself; a job running right now is not detected.
- `playbook-freeze-and-verify/scripts/test_digest.py -- COMMAND`: runs the command, writes the full log to a file, ends with the command's own exit code, and prints the exact command, code, time, counts (unittest, pytest, jest, go test, otherwise `unknown`), failed test names, and the last lines only on failure. `--timeout` ends the command (exit 124) and SIGINT, SIGTERM and SIGHUP end it too (128 plus the signal). It makes no new process group, so it also works inside `heavy_run.py -- ...` (tested); there its default log is in the run's private TMPDIR, which the runner removes, so pass `--log-file` to keep it.
- `playbook-freeze-and-verify/scripts/ci_poll.py RUN_ID`: watches one CI run with `gh run view --json` at a fixed interval (default 120 s, at most 60 minutes), prints a line only when the state changes, and holds one lock per run so a second poller of the same run refuses to start. Exit 0 success, 1 any other conclusion, 75 time limit, 2 error.

All three are Python 3.9 or later, standard library only, no shell, every subprocess has a time limit, and they mark their result `self_attested_only`. Evidence: TESTED LOCALLY (`tests/test_resume_reconcile.py`, `tests/test_test_digest.py`, `tests/test_ci_poll.py`, with fake `git` and `gh` on `PATH`; negative controls include a failing command, no `gh`, damaged JSON, a timeout, a signal and a second poller). Against real `gh` they were only tried read-only by hand. Not measured: any effect on context or cost.

## Change D: output limits and code intelligence pointers

Problem. Test logs and file reads fill the context. The Claude Code costs page trims test output with `| tail`, which hides the exit code and breaks convention 7 of the playbook.

Change.

- `CONTROL/scripts/output_trim_hook.py`: a `PreToolUse` hook for the Bash tool. A command that is one simple call of a runner listed in a JSON file (`CONTROL/examples/output_trim_runners.json`) is rewritten to run the same words through `test_digest.py`, so the exit code survives. Pipes, lists, redirects, substitutions, globs, comments, background runs, commands already wrapped in `heavy_run.py` or `test_digest.py`, and other tools are left alone. It is a convenience, not a security control: it never allows, denies or asks, and a damaged event or configuration lets the command through unchanged with exit 0.
- `CONTROL/examples/claude_hook_fragment_with_trim.json`: the released guard entry unchanged, then the trim entry. Append the second object to your existing `PreToolUse` array; do not replace the array.
- `OPERATIONS/CONTEXT_BUDGET.md`: 43 lines of pointers (code intelligence plugin, subagents, `/usage`, `Read` deny rules). No promised saving.

Minimum Claude Code version: the changelog first lists PreToolUse `updatedInput` in 2.0.10. Version 2.1.326 improved how a rewrite is kept when more than one hook answers a call, so use that or later. `onFailure` (used by the guard entry) needs 2.1.295. The local CLI at the time of writing was 2.1.300.

Two behaviours to know, both from the hooks documentation. First, hooks that match one event run in parallel, so the order in the file is not an order of execution. The two hooks here do not depend on order: each sees the original input, and a guard denial wins over any rewrite (`deny` outranks the other decisions). Second, the rewritten command is checked against your permission rules as rewritten: a rule that allowed `npm test` does not allow its wrapped form, so a prompt can appear. Do not add an allow rule for `test_digest.py`: it would approve any command passed through it. In auto mode a hook change without a `permissionDecision` can be denied once ("a hook changed this call's input after auto mode reviewed it").

Evidence: TESTED LOCALLY (`tests/test_output_trim_hook.py`, including a fake runner that fails and whose exit code reaches the end, and a control showing that the `tail` filter would hide it; `tests/test_context_doc.py`). The hook was not run inside a live Claude Code session.

## Next-release follow-ups (Coding v6.12)

These change released Coding playbook text, so they wait for the release and are listed here, not applied:

- `TEMPLATES/CLAUDE.md` is replaced by the template in this folder.
- `START_HERE.md`, first hour, step 3: "Create a short root `TEMPLATES/CLAUDE.md` and `TEMPLATES/AGENTS.md`" gains one sentence: the project `CLAUDE.md` imports `AGENTS.md` with `@AGENTS.md`.
- `START_HERE.md`, first hour, step 4: "Read `CORE_RULES.md`, `PLAYBOOK.md` and one `ROUTES/` file" names the route skills of change B.
- `START_HERE.md`, first hour, step 3, and `BOOTSTRAP/PROJECT_LAUNCH.md`, repository and instructions item: copy `SKILLS/` into the project's `.claude/skills/` beside the two instruction files.
- A new `SKILLS/` folder in the package, with `SKILLS/INSTALL.md`, and the package manifest lists it.
- `AGENTS/lead.md`, the resume paragraph, names the skill `playbook-resume`.
- `OPERATIONS/AGENT_TEAM_CONVENTIONS.md`, convention 7, adds: run tests through `test_digest.py`, which keeps the exit code.
- `CONTROL/README.md` and `CONTROL/examples/`: the trim hook, its runner list and the combined settings fragment; `CONTROL/scripts/` gains `output_trim_hook.py` and its tests.
- `OPERATIONS/CONTEXT_BUDGET.md` is added; `START_HERE.md` links it once.

## Limits

- The rules are a shortened restatement. A reader who needs the exact wording still reads `CORE_RULES.md`.
- Imports are expanded at launch and count toward context. The import brings the whole `AGENTS.md` in, so a long `AGENTS.md` costs on every turn. The documentation recommends staying under 200 lines per `CLAUDE.md`.
- Claude Code reads an `@` import in a `CLAUDE.md` even where the path appears in prose, unless it is in backticks. Keep other mentions of the file in backticks.
- Reading `AGENTS.md` without an import needs Claude Code 2.1.277 or later; the import works without that.
- Other agents read their own instruction file. See "Using another agent" in the repository `AGENTS.md`.

## Facts relied on

Read on 2026-12-11 from code.claude.com/docs/en (memory, skills, hooks, costs, context-window, changelog pages). The changelog page then listed 2.1.345 (10 December 2026) as the latest release; the local CLI was 2.1.300. The documentation differs from the task brief in these places: hooks that match the same event run in parallel (so there is no "guard first" ordering); the skill description limit is 1,536 characters combined with `when_to_use`; imports stop at four hops; a `Compact instructions` heading is documented as a CLAUDE.md feature in the costs page. The skills page also says: skill bodies are only partly restored after compaction (the first 5,000 tokens each, 25,000 in all); only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools` are accepted outside Claude Code; `SKILL.md` should stay under 500 lines (this candidate sets 150). The hooks page says matching hooks run in parallel and `updatedInput` is checked against permission rules as returned; it states no minimum version for `updatedInput`, so the changelog was used (2.0.10). The costs page example for trimming test output uses `| tail`, which this candidate replaces.

## Checks

From this folder: `python3 -I -B -m unittest discover -s tests`. The repository's own checks (`python3 -I scripts/validate.py`, `python3 -I -m unittest discover -s tests`, `python3 -I scripts/check_candidate.py --all`) must still pass. A wrapper in the repository `tests/` folder that runs this suite in CI is a protected file and is proposed in the issue, not added here.
