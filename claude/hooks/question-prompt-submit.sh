#!/usr/bin/env bash

# UserPromptSubmit hook: a prompt that starts with "Q:" or "q:" is a question, not a task.
# Add a per-turn instruction that keeps the turn read-only, so the question is
# answered instead of acted on. The same instruction is the body of the /ask command
# (commands/ask.md); keep the two in step.

prompt=$(jq -r '.prompt // ""')

# Leading whitespace is allowed; the letter may be upper or lower case, and the
# colon may be ASCII or full-width.
[[ ${prompt} =~ ^[[:space:]]*[Qq](:|：) ]] || exit 0

jq -n --arg ctx 'The user marked this prompt as a question (it starts with "Q:" or "q:"). Answer it; do not act on it. For this turn, do not edit or create files, commit, push, open or merge PRs, spawn workers or subagents that change state, or run any command that changes state. This overrides any output style or mode that says to execute immediately. Read-only investigation is allowed and expected when the answer depends on it: read files, search code, inspect git history, query docs. Lead with the direct answer, then the evidence (file:line, command output, source). If an action looks warranted, say what you would do and stop; the user will ask for it in a separate prompt.' \
  '{hookSpecificOutput: {hookEventName: "UserPromptSubmit", additionalContext: $ctx}}'
