---
name: skill-router
license: Apache-2.0
description: Pick the single best-matching installed skill for an engineering request with Jev (TypeSafe's System One model) and load it only when Jev is at least 70% confident, so unrelated skill instructions stay out of context. Use whenever the user wants a request routed to a skill, asks which skill fits a task, or wants the skill router set up, tested, validated, tuned, or its automatic routing switched on or off, even if they only say "route this", "jev route this", "which skill should handle this?" or "turn skill routing on".
---

# Skill router

Find the one installed skill that directly matches an engineering request, with a
confidence score, and load it only at 70% or more. Otherwise pick skills the way
you normally would. The goal is a lean context: one skill's instructions instead
of several plausible ones, and none when nothing fits.

Jev is a decision model, not a chat model. It answers typed questions about the
request and the skill directory and returns probabilities; it cannot run tools,
edit files or write code, and here it is asked nothing else. All decisions
(threshold, fallback, what to load) are made by `scripts/skill_router.py`.

`$ROUTER` below means `python3 <this skill's directory>/scripts/skill_router.py`. The
script needs only the standard library and `TYPESAFE_API_KEY` in the environment.
Never print or read that key yourself; the script reads it.

State (the installed copy of the script, the index, the validation cases, the
log) lives in `~/.claude/skill-router/`. `CLAUDE_CONFIG_DIR` or `SKILL_ROUTER_HOME`
moves it; `setup` prints the real location, and that is the path to use wherever
this document writes `~/.claude/skill-router/`.

## Route a request

```bash
$ROUTER route "<the user's request, word for word>"
```

```
skill: oh-my-claudecode:fix-ci
confidence: 91%
decision: load (match; 412 ms)
```

Pass the request verbatim. Jev judges the user's own words, and a paraphrase
changes the evidence it sees.

- **`decision: load`**: load that skill with the Skill tool, tell the user in one
  line (`Skill: <name> (Jev confidence 91%)`), then do the task. Do not load
  other skills "just in case"; avoiding that is the reason the router exists.
  Load another one later only if the work clearly turns out to need it.
- **`decision: fallback`**: choose skills as you would without this router. This
  covers every non-match: confidence under 70%, no suitable skill (`skill: None`),
  a Jev error, a timeout, a missing API key. The `best candidate` on a fallback
  line is for diagnosis only; do not load it on the router's word.

Add `--explain` to see the gate values and each candidate's scores, or `--json`
for the full result.

## First-time setup in a workspace

Work through these in order. Automatic routing stays OFF throughout; setup never
enables it.

1. **Tell the user what leaves the machine** (see "What is sent to TypeSafe"),
   unless they already asked for routing with Jev, which is the permission.
2. **Install and index.** Run `$ROUTER setup`. It copies the script to
   `~/.claude/skill-router/skill_router.py` (a stable path for the hook and for
   commands the user types), scans the installed skills (personal, project and
   enabled plugins, including slash commands), writes the compact directory, and
   prints whether automatic routing is on.
3. **Make the directory match what this session can load.** `$ROUTER list` prints
   every indexed skill as `name [domain]: one-line purpose`. The scan only sees
   skills that exist as files, so compare it with your own available-skills
   listing, in both directions, then run `$ROUTER index`.

   Add the skills the scan lacks (built-in skills, skills provided by MCP
   servers, account skills) to `~/.claude/skill-router/extra-skills.json`:

   ```json
   [{"name": "code-review", "description": "Review the current diff or a PR for correctness bugs."}]
   ```

   - Cover code generation, debugging, refactoring, testing, code review,
     security auditing, performance profiling, architecture and API design,
     database migrations, and CI/CD or infrastructure, wherever such a skill
     exists. Tell the user which of these categories has no skill at all.
   - Add a skill only if you can state its purpose from its listing entry or
     its SKILL.md. An invented one-liner routes worse than a missing skill.
   - Leave out skills that only a line typed by the user may start; a `load`
     decision on them could not be carried out.
   - One entry per skill when the listing shows it under two names.
   - Each entry adds about 50 tokens to every routing call, so skills that have
     nothing to do with engineering work can stay out.

   Remove the indexed skills your listing does not have, since the Skill tool
   cannot load them, by setting them to `null` in
   `~/.claude/skill-router/overrides.json`:

   ```json
   {"some-plugin:unloadable-skill": null}
   ```
4. **Validate** (next section) and report the table.
5. **Show the activation commands** (section "Commands to give the user") and
   confirm that automatic routing is OFF.

## Validation

`~/.claude/skill-router/validation-cases.json` holds ten requests: feature
implementation, debugging, refactoring, testing, PR review, security audit,
performance, API/schema design, CI/CD troubleshooting, and one out-of-scope
request that must return None. Replace a request with one from the user's real
work when a category does not suit the workspace.

1. **Fix the expected answers before routing anything.** For each case set
   `accept` to the skill names from `$ROUTER list` that would be a correct load:
   skills made for that kind of task, not ones that merely touch the topic (a
   Datadog log skill is not a debugging skill). Use `[]` when loading nothing is
   the only correct outcome, and add `"None"` next to skill names only when no
   indexed skill is made for the category, so that declining is also right.
   Deciding after seeing the results grades the router against itself.
2. Run `$ROUTER validate` (ten routing calls; about 90k tokens, under half a cent,
   on a 150-skill directory) and show the user its table as printed, followed
   by the "Expected answers" lines so they can see what each pass rests on:

   | # | Category | Engineering request | Selected skill | Confidence | Correctness |
   |---|---|---|---|---|---|

   `fail (wrong)` means a wrong skill would have been loaded, which is the costly
   kind. `fail (miss)` means the router declined although a skill fits; the
   normal selection still runs, so it costs nothing but the lost shortcut.
   `fail (error)` means Jev was unreachable or too slow. Point out any pass
   within a few points of 70%: it can flip between runs.
3. **For every failed case, propose a better one-line description** of the skill
   that should have won (and of the one that wrongly did). The printed evidence
   shows each candidate's scores next to its current one-liner. Descriptions that
   route well say what the skill does, to what, and what it produces; ones that
   route badly open with a slogan, a metaphor or the plugin's own jargon. A
   one-liner that fits every coding request ("carry a task through to working
   code") wins requests it should not: state the scope it is meant for and the
   nearby case it is not for.
   Try a proposal without touching the skill: put it in
   `~/.claude/skill-router/overrides.json` as `{"<skill name>": "<one line>"}`, run
   `$ROUTER index`, then `$ROUTER validate` again. Give the user the wording to put in
   the skill's own `description`; do not edit plugin caches. Judge a new wording
   on requests you did not tune it on.

## Automatic mode

`$ROUTER auto on` registers a `UserPromptSubmit` hook that routes every prompt and,
on a match of 70% or more, adds one line to the turn naming the skill and its
confidence. When such a `<skill-router>` note appears, treat it like a
`decision: load` result, unless it plainly does not fit what the user asked.
Without a note, select skills normally. The hook prints nothing on a fallback, on
slash commands, on very short prompts, and on prompts not typed by the user.

- `auto on` writes one scope: `--scope local` (default;
  `.claude/settings.local.json`, this workspace and this user only),
  `--scope project`, or `--scope user` (every workspace). `auto off` without a
  scope removes the hook from all three, and `auto status` names the scopes in
  which it is on.
- It applies to sessions started after the change. `/hooks` shows whether a
  running session has it.
- Latency: two small requests on one connection, about 0.4 s per routed prompt
  and about 0.05 s for a skipped one, cut off at `SKILL_ROUTER_TIMEOUT_MS`
  (default 2000). Past the deadline the turn proceeds untouched.
- Turn it on only when the user asks: it sends every prompt to TypeSafe.

## Commands to give the user

Show these with the installed path that `setup` printed (the table uses the
default one):

| Purpose | Command |
|---|---|
| Test one request | `python3 ~/.claude/skill-router/skill_router.py route "<request>" --explain` |
| Run the validation set | `python3 ~/.claude/skill-router/skill_router.py validate` |
| Enable automatic routing | `python3 ~/.claude/skill-router/skill_router.py auto on` |
| Disable automatic routing | `python3 ~/.claude/skill-router/skill_router.py auto off` |
| Check the state | `python3 ~/.claude/skill-router/skill_router.py auto status` |
| Refresh the directory | `python3 ~/.claude/skill-router/skill_router.py index` |

## What is sent to TypeSafe

Each routing call sends the request text (first 4,000 characters) and the skill
directory (names, descriptions, and for the few finalists the opening of their
SKILL.md) to `api.typesafe.ai`, billed to the user's `TYPESAFE_API_KEY`. A call
costs well under a tenth of a cent at the published per-token price. For each
`route` and hook call the local log `~/.claude/skill-router/route.jsonl` keeps the
decision, latency and a hash of the request, not its text.

## When routing looks wrong

Check in this order, and prefer a fix to the directory over a fix to the wording
of the questions:

1. Is the right skill in `$ROUTER list`, and is the wrong one loadable at all? Add
   or remove it (setup step 3).
2. Does its one-liner say what it does? Fix it through `overrides.json`.
3. `--explain`: was the request stopped at the gate, ranked low, or rejected by
   the `fits` score? Read `references/design.md` for what each number means, how
   large directories are split into domain groups, and which changes are safe.

Environment switches: `SKILL_ROUTER_TIMEOUT_MS`, `SKILL_ROUTER_MODEL` (pin a version
such as `jev-1.14.0` once thresholds matter to you; the default alias moves with
releases), `SKILL_ROUTER_HOME` (state directory), `--project <dir>`.
