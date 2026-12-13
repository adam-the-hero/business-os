# Context budget: pointers for Claude Code

Candidate guidance, not released. Pointers to the Claude Code documentation, read on 2026-12-11. It promises no saving and nothing here was measured: where a page says "reduces", this file says only that the page does. Check the current page before you rely on a detail.

## Code intelligence plugin (LSP)

- When: a typed language, unfamiliar code, and exploration that is mostly search followed by reading several files. The plugin gives symbol navigation (go to definition, references) and reports type errors after edits.
- It needs two things, in this order: the language server binary installed and on the `PATH` of the shell that starts `claude`, then the plugin for that language from the official marketplace.
- It works in terminal sessions. Cloud sessions do not start plugin language servers, so there is no navigation or diagnostics there.
- Not needed for a small project, a language with no plugin, or a one-file change. Check that it works before you tell agents to use it.
- Docs: plugins/code-intelligence and the costs page, section on code intelligence plugins.

## Hand a noisy operation to a subagent

- Candidates: a broad search across many files, reading a long log, fetching documentation, running a long test suite.
- The subagent works in its own context and returns a summary, so the long output stays out of the lead's context. Its requests still draw on your usage, and a smaller model can be chosen for it (`model` in its configuration).
- A summary is not evidence. The lead still needs the exact SHA and tree, the real exit codes and the log path (`CORE_RULES.md` rule 6), so ask for those in the report.
- Do not start a subagent where the digest script already shortens the output: `playbook-freeze-and-verify` runs tests through `test_digest.py`.
- Agent teams use more usage than one session. Keep each task small. Docs: costs page, delegate verbose operations to subagents.

## Read `/usage` and `/context`

- `/usage`, Session block: token usage of the main conversation. It does not cover subagents.
- On subscription plans `/usage` also lists recent usage attributed to skills, subagents, plugins and each MCP server, as a share of the total. Read it as where recent requests went, not as a cost per skill.
- `/context` shows what is using space in the context now. Use it after installing the skills or a plugin.
- Compare before and after on the same kind of task over several sessions. One session proves nothing.

## `Read` deny rules for generated and vendored code

- A `Read` deny rule in `permissions.deny` stops Claude's file tools opening a path. Example paths: `Read(./node_modules/**)`, `Read(./dist/**)`, `Read(./vendor/**)`, `Read(./**/*.min.js)`. Rules use gitignore patterns.
- Apply them to code nobody should edit by hand: dependency folders, build output and generated clients.
- The documentation calls the application to Grep and Glob best effort. These rules keep the context clean; they are not a security boundary. Credentials are protected by `pretool_guard.py` and by keeping secrets out of the coding identity.
- A denied path hides a real cause when the bug is in generated code. Name the generator in `AGENTS.md` so the agent changes the source and regenerates.
- Settings go in `.claude/settings.json`, reviewed like any other change to permissions. Docs: permissions page, Read and Edit.

## Trim test output without hiding the exit code

- The costs page shows a hook that appends `| tail -n 100` to test commands. That hides the exit code (convention 7 of `OPERATIONS/AGENT_TEAM_CONVENTIONS.md`).
- `CONTROL/scripts/output_trim_hook.py` rewrites a plain runner command to go through `test_digest.py`, which keeps the code. Setup and limits are in `README.md`, change D.

## Evidence level

SPECIFIED. No measurement of tokens, cost or time was made for any pointer above.
