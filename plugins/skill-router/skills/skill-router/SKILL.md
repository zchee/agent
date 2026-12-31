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
script needs only the standard library and one API key in the environment:
`TYPESAFE_API_KEY` to call TypeSafe, `OPENROUTER_API_KEY` to call Jev through
OpenRouter, or `GEMINI_API_KEY` (else `GOOGLE_API_KEY`) to call Google's decision model
`gemini-decision-2`; the same model on Google's Vertex AI needs a project
and a gcloud login instead (see "Choosing the provider"). Never print or read any
of the keys or tokens yourself; the script reads them.

State (the installed copy of the script, the index, the validation cases, the
log) lives in `~/.claude/skill-router/` on Claude Code (`CLAUDE_CONFIG_DIR` moves
it) or `~/.gemini/skill-router/` on Antigravity (`GEMINI_HOME` moves it).
`SKILL_ROUTER_HOME` overrides both; `setup` prints the real location, and that
is the path to use wherever this document writes `~/.claude/skill-router/`. Pass
`--host agy` (or `--host claude`) before the command when auto-detection needs
an override.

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

- **`decision: load`**: load that skill before starting—with the Skill tool in
  Claude Code, or by reading its `SKILL.md` with `read_file` in Antigravity—tell
  the user in one line (`Skill: <name> (Jev confidence 91%)`), then do the task.
  Do not load other skills "just in case"; avoiding that is the reason the
  router exists. Load another one later only if the work clearly turns out to
  need it.
- **`decision: fallback`**: choose skills as you would without this router. This
  covers every non-match: confidence under 70%, no suitable skill (`skill: None`),
  a Jev error, a timeout, a missing API key, an unknown provider name. The
  `best candidate` on a fallback
  line is for diagnosis only; do not load it on the router's word.

Add `--explain` to see the gate values and each candidate's scores, or `--json`
for the full result.

## Choosing the provider

Jev is served by TypeSafe and, in the same request and response format, by
OpenRouter. Google's Decisions API (Generative Language API) serves its own
decision models, `gemini-decision-2` and `gemini-decision-1`, which answer the
same question types in a different envelope; the script translates both ways.
Google Cloud serves the same Decisions API on Vertex AI as an allowlisted preview
with `gemini-decision-2` and the earlier preview IDs `gemini-decision-exp2`
(Gemini Decision 2) and `gemini-decision-exp`. The questions, the thresholds and
the decision are the same on all four; the endpoint, the credential, the bill
and, for Gemini and Vertex AI, the model differ.

| Provider | Key | Endpoint |
|---|---|---|
| `typesafe` | `TYPESAFE_API_KEY` | `https://api.typesafe.ai/v1/systemone` |
| `openrouter` | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1/systemone` |
| `gemini` | `GEMINI_API_KEY`, else `GOOGLE_API_KEY` | `https://generativelanguage.googleapis.com/v1beta/decisions` |
| `vertex` | `SKILL_ROUTER_VERTEX_ACCESS_TOKEN`, else `gcloud auth print-access-token` | `https://aiplatform.googleapis.com/v1beta1/projects/<project>/locations/global/decisions` |

- Name the provider with `$ROUTER --provider openrouter <command>` (the option goes
  before the command) or with `SKILL_ROUTER_PROVIDER=openrouter`. Without either,
  the script calls TypeSafe when `TYPESAFE_API_KEY` is set and OpenRouter when
  only `OPENROUTER_API_KEY` is.
- Gemini and Vertex AI are used only when named. `GEMINI_API_KEY`,
  `GOOGLE_API_KEY` and `GOOGLE_CLOUD_PROJECT` are often set for other Google
  tools, and their presence must not send the request and the skill directory to
  Google. The Gemini key is read from `GEMINI_API_KEY` first and from
  `GOOGLE_API_KEY` when that is unset or empty, the reverse of Google's SDKs:
  `GOOGLE_API_KEY` is often a key for other Google APIs, which the Gemini API
  rejects (`API_KEY_INVALID`).
- Vertex AI reads the project from `SKILL_ROUTER_VERTEX_PROJECT`, else
  `GOOGLE_CLOUD_PROJECT`, and runs `gcloud auth print-access-token` once per
  route unless `SKILL_ROUTER_VERTEX_ACCESS_TOKEN` is set; the token is never
  stored. The project must be allowlisted for the preview and the account needs
  `aiplatform.endpoints.predict` on it. Without a project, a token or `gcloud`
  on `PATH`, the route falls back and says which. `SKILL_ROUTER_ENDPOINT` is
  refused for Vertex AI unless it is a loopback address or an `https`
  `googleapis.com` host, so the Google token cannot reach another vendor.
- The 70% threshold and the gate were set for Jev. `gemini-decision-2` passed 10
  of 10 validation cases on 2026-12-18 through both Gemini and Vertex AI, and
  `gemini-decision-1` passed 9 of 10 on 2026-12-11, each with no wrong load; run
  `$ROUTER --provider gemini validate` (or `--provider vertex`) on the user's own
  directory before relying on it. Google says thresholds do not carry over from
  Gemini Decision 1, so validate again after switching between the two.
- `auto status` and `setup` print the provider this environment selects and
  whether its key is present. `route --explain` prints the provider and the
  model that answered and, on OpenRouter, what the call cost.
- Tell the user which provider a route used when it is not the one they named.
  Do not switch providers to get around a failure; report the reason instead.

## Choosing the model

TypeSafe and OpenRouter default to the alias `jev-latest`; Gemini and Vertex AI
default to `gemini-decision-2`. `$ROUTER models`
lists the models the selected provider
publishes; `$ROUTER --provider openrouter models` lists another provider's.
TypeSafe's list can hold its aliases only; it accepts the versioned names too.
Gemini's list holds only the models that serve `createDecision`. Vertex AI
documents no list, so `models` prints the three IDs it serves without a request.

- `$ROUTER --model <name> <command>` names the model for one command (the option
  goes before the command). In the environment, `SKILL_ROUTER_TYPESAFE_MODEL`,
  `SKILL_ROUTER_OPENROUTER_MODEL`, `SKILL_ROUTER_GEMINI_MODEL` and
  `SKILL_ROUTER_VERTEX_MODEL` name it for one provider, and `SKILL_ROUTER_MODEL`
  for a Jev provider (TypeSafe, OpenRouter) whose own variable is not set. The
  order is: the option, the provider's variable, `SKILL_ROUTER_MODEL` (not on
  Gemini or Vertex AI, which have no Jev), the provider's default.
- The providers spell the same version differently: `jev-1.14.0` at TypeSafe,
  `jev-1.14` at OpenRouter. A name the provider does not know is an `http 400`
  fallback on every route, so pin a version with the per-provider variables.
- OpenRouter also serves decision models of other vendors, for example
  `liquid/d1.2`. They answer the same questions, but the 70% threshold, the gate
  and the size limits were set for Jev, and the request and the skill directory
  then go to that vendor too. Get the user's agreement to send the directory
  there first, then run `$ROUTER --provider openrouter --model <name> validate`
  before relying on the model.
- `auto status` prints the model this environment selects. `route --explain`
  prints the model that answered and, when it differs, the name that was asked
  for; Gemini names no answering model, so only the requested name is printed.
  The hook's note and the one-line announcement name `gemini-decision-2` (or the
  model asked for) on Gemini and Vertex AI, and say "Jev" on TypeSafe and
  OpenRouter, whichever
  model answered there; name the model yourself when an OpenRouter route used a
  model that is not Jev.

## First-time setup in a workspace

Work through these in order. Automatic routing stays OFF throughout; setup never
enables it.

1. **Tell the user what leaves the machine and to which provider** (see "What
   leaves the machine"), unless they already asked for routing with Jev through
   that provider, which is the permission.
2. **Install and index.** Run `$ROUTER setup`. It copies the script to the
   host's state directory (`~/.claude/skill-router/skill_router.py` or
   `~/.gemini/skill-router/skill_router.py`, a stable path for the hook and for
   commands the user types), scans the installed skills (Claude Code: personal,
   project and enabled plugins, including slash commands; Antigravity: workspace
   `.agents/skills`, `.agents/skills.json`, `.agents/plugins`,
   `.agents/plugins.json`, `~/.gemini/config/skills`,
   `~/.gemini/antigravity-cli/skills`, `~/.gemini/config/plugins`,
   `~/.gemini/config/skills.json`, and `~/.gemini/config/plugins.json`), writes
   the compact directory, and prints whether automatic routing is on.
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

`$ROUTER auto on` registers a prompt hook (`UserPromptSubmit` on Claude Code,
`PreInvocation` on Antigravity) that routes every prompt and, on a match of 70%
or more, adds one line to the turn naming the skill and its confidence. When
such a `<skill-router>` note appears, treat it like a `decision: load` result,
unless it plainly does not fit what the user asked. Without a note, select
skills normally. The hook prints nothing (or `{}` on Antigravity) on a fallback,
on slash commands, on very short prompts, and on non-human wakeups.

- On Claude Code, `auto on` writes one scope: `--scope local` (default;
  `.claude/settings.local.json`, this workspace and this user only),
  `--scope project`, or `--scope user` (every workspace). On Antigravity, it
  writes `--scope project` (default; `.agents/hooks.json`) or `--scope user`
  (`~/.gemini/config/hooks.json`); `--scope local` is not supported. `auto off`
  without a scope removes the hook from every scope of the active host, and
  `auto status` names the scopes in which it is on.
- It applies to sessions started after the change. `/hooks` shows whether a
  running session has the hook.
- Latency: two small requests on one connection, about 0.4 s per routed prompt
  (about 0.8 s through OpenRouter or Gemini) and about 0.05 s for a skipped one, cut off
  at `SKILL_ROUTER_TIMEOUT_MS`
  (default 2000, 4000 on Vertex AI). Past the deadline the turn proceeds
  untouched.
- The hook picks the provider and the model from its own environment, which is
  not always the shell `auto status` ran in. `$ROUTER --provider openrouter auto on`
  writes the provider into the hook command, and `--model <name>` writes the
  model together with its provider. `auto on` without the options removes both.
- Turn it on only when the user asks: it sends every prompt to the provider.

## Commands to give the user

Show these with the installed path that `setup` printed (the table uses the
default one):

| Purpose | Command |
|---|---|
| Test one request | `python3 ~/.claude/skill-router/skill_router.py route "<request>" --explain` |
| Test one request through OpenRouter | `python3 ~/.claude/skill-router/skill_router.py --provider openrouter route "<request>" --explain` |
| Test one request through Gemini | `python3 ~/.claude/skill-router/skill_router.py --provider gemini route "<request>" --explain` |
| Test one request through Vertex AI | `SKILL_ROUTER_VERTEX_PROJECT=<project> python3 ~/.claude/skill-router/skill_router.py --provider vertex route "<request>" --explain` |
| List the models of a provider | `python3 ~/.claude/skill-router/skill_router.py --provider openrouter models` |
| Test one request with another model | `python3 ~/.claude/skill-router/skill_router.py --model jev-1.13.0 route "<request>" --explain` |
| Run the validation set | `python3 ~/.claude/skill-router/skill_router.py validate` |
| Enable automatic routing | `python3 ~/.claude/skill-router/skill_router.py auto on` |
| Disable automatic routing | `python3 ~/.claude/skill-router/skill_router.py auto off` |
| Check the state | `python3 ~/.claude/skill-router/skill_router.py auto status` |
| Refresh the directory | `python3 ~/.claude/skill-router/skill_router.py index` |

## What leaves the machine

Each routing call sends the request text (first 4,000 characters) and the skill
directory (names, descriptions, and for the few finalists the opening of their
SKILL.md) to the provider: `api.typesafe.ai`, billed to the user's
`TYPESAFE_API_KEY`, `openrouter.ai`, billed to their `OPENROUTER_API_KEY`, or
`generativelanguage.googleapis.com`, billed to the Google Cloud project of their
`GEMINI_API_KEY` (or `GOOGLE_API_KEY`), or `aiplatform.googleapis.com` through
their allowlisted project, not billed during the preview. OpenRouter passes the
request on to the vendor of the selected
model (TypeSafe for Jev), so both companies see it. Google's pricing page says
free-tier input is used to improve its products and paid-tier input is not;
say which applies when the user has not chosen. The Vertex AI preview's terms
forbid confidential data and production use: tell the user before turning
automatic mode on with `vertex`, since it sends every prompt. A call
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

Environment switches: `SKILL_ROUTER_HOST` (`claude` or `agy`),
`SKILL_ROUTER_PROVIDER` (`typesafe`, `openrouter`,
`gemini` or `vertex`), `SKILL_ROUTER_VERTEX_PROJECT`, `SKILL_ROUTER_TIMEOUT_MS`,
`SKILL_ROUTER_TYPESAFE_MODEL`, `SKILL_ROUTER_OPENROUTER_MODEL`,
`SKILL_ROUTER_GEMINI_MODEL`, `SKILL_ROUTER_VERTEX_MODEL` and
`SKILL_ROUTER_MODEL` (pin a version once thresholds matter to you; the default
alias moves with releases, see "Choosing the model"), `SKILL_ROUTER_HOME` (state
directory), `GEMINI_HOME` (Antigravity root, default `~/.gemini`),
`--project <dir>`.
