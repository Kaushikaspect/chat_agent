---
name: agent-handoff
description: Leave simple handoff notes and artifacts for other agents in the same session.
allowed-tools: session_file_read session_file_write
---

# Agent Handoff

Use this skill when you need to pass useful work to another agent in the same session.

## Goal

Leave a short, clear artifact that another agent can read without needing the full chat history.

## Working Rules

1. Write handoff files under your own temp directory.
2. Prefer simple Markdown or JSON.
3. Keep the handoff short and practical.
4. Include only the facts another agent needs to continue.
5. Read an existing handoff file before overwriting it.

## Suggested Handoff Content

- task completed
- current status
- important findings
- files created or updated
- recommended next step

## Suggested Workflow

1. Use `session_file_read` if you need to inspect an existing handoff artifact.
2. Summarize the current work in a short structured format.
3. Use `session_file_write` to save the handoff in your temp directory.
4. Mention the file path clearly in your response when helpful.
