# Installing the playbook skills

Skills are folders, each with a `SKILL.md`. Claude Code finds project skills in `.claude/skills/<skill-name>/SKILL.md`. Facts here are from the Claude Code documentation read on 2026-12-11 (skills page); check the current page before relying on them.

## Copy

From the root of the project, with the candidate at `PATH_TO_CANDIDATE`:

```sh
mkdir -p .claude/skills
cp -R PATH_TO_CANDIDATE/SKILLS/playbook-* .claude/skills/
```

Copy each skill folder whole, so that any `scripts/` folder inside it comes too. Do not copy `INSTALL.md` into `.claude/skills/`; it is not a skill. Commit the folders: a linked Git worktree and a cloud session only see committed project skills, and a skill kept only in `~/.claude/skills/` is not loaded by cloud scheduled tasks.

Each skill refers to files of the Coding playbook by a path relative to the playbook (for example `OPERATIONS/DISK.md`). The project `CLAUDE.md` records the installed playbook path in its placeholder; the agent resolves those paths from there.

## Monorepo

- Put skills that apply to the whole repository in the root `.claude/skills/`. Claude Code searches the directory where it starts and every parent up to the repository root.
- A `.claude/skills/` folder below the starting directory is not loaded at startup. It loads the first time Claude reads or edits a file in that subdirectory, and stays available for the session.
- If two skills share a folder name, both stay available and the nested one is addressed by its path, for example `/apps/web:playbook-resume`.
- Install the playbook skills once at the root unless one package really needs different ones.

## Check that they load

1. Start a new session in the project, or edit a skill folder in a running session (Claude Code watches the skills folders).
2. Run `/skills`. All eight names should be listed. `playbook-project-launch` is typed by a person and is hidden from automatic use by `disable-model-invocation: true`.
3. Ask for something a description covers, such as "resume after compaction". Claude should name the skill it loads.
4. After a compaction (`/compact`), the skill descriptions are rebuilt and reloaded (Claude Code 2.1.304 or later, per the documentation). A skill that was invoked is re-attached only in part: the first 5,000 tokens of each, within a shared budget of 25,000. Keep the key instructions at the top of a skill, as these skills do.
5. For a skill that is missing: check that the folder name equals the `name` field, that the file is called `SKILL.md`, and run `claude --debug` to read the skill messages.

## Limits

- `disable-model-invocation` works in Claude Code only. A claude.ai upload or the Skills API accepts only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools`, and rejects other keys with an error.
- Skill descriptions are in context all the time. This candidate keeps each description short; the documented cap is 1,536 characters for the description and `when_to_use` together.
- Other agents that do not read `.claude/skills/` can open a `SKILL.md` as a plain instruction file. See "Using another agent" in the repository `AGENTS.md`.
