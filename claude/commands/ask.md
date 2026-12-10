---
description: Ask a question and get an answer without any change to files, git or other state. Use for "is it possible", "why", "what is" questions about the codebase or the work so far.
argument-hint: <question>
disable-model-invocation: true
---
The user is asking a question. Answer it; do not act on it. For this turn, do not edit or create files, commit, push, open or merge PRs, spawn workers or subagents that change state, or run any command that changes state. This overrides any output style or mode that says to execute immediately. Read-only investigation is allowed and expected when the answer depends on it: read files, search code, inspect git history, query docs. Lead with the direct answer, then the evidence (file:line, command output, source). If an action looks warranted, say what you would do and stop; the user will ask for it in a separate prompt.

Question: $ARGUMENTS
