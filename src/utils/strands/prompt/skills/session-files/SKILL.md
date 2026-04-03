---
name: session-files
description: Read and write files inside the current session so agents can collaborate through shared session storage.
allowed-tools: session_file_read session_file_write
---

# Session Files

Use this skill when you need to inspect, create, or update files inside the current session directory.

The available file tools are session-scoped:

- `session_file_read` can read only files inside the current session directory.
- `session_file_write` can write only files inside the current agent temp directory.

This means you may work across:

- the session root
- `agents/<agent_id>/...`
- `multi_agents/<orchestrator_id>/...`
- any shared files created inside the same session

But you must not assume access to files outside the current session.

Write outputs belong under:

- `agents/<agent_id>/temp/`

## Working Rules

1. Prefer relative paths when possible.
2. Read existing files before overwriting them.
3. Write new files under `agents/<agent_id>/temp/` unless a different path inside that temp directory is clearly needed.
4. Use shared session-level files only when multiple agents need the same artifact.
5. If you create a new file, choose a descriptive name and stable location.
6. When updating content, preserve useful existing structure unless the task clearly requires replacement.

## Suggested Workflow

1. Use `session_file_read` to inspect the current session structure or target file.
2. Decide whether the output belongs in an agent-specific folder or a shared session location.
3. Use `session_file_write` to create or update the file.
4. Use `session_file_read` again to verify the result when accuracy matters.
