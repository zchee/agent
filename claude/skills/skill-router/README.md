# skill-router

A skill router for [Claude Code](https://code.claude.com/). Given an engineering
request, it asks [Jev](https://docs.typesafe.ai/) (TypeSafe's System One model)
which installed skill directly matches, and reports that skill with a confidence
score. The agent loads the skill only at 70% confidence or more; otherwise it
selects skills the way it normally does.

The point is a lean context: one skill's instructions are loaded instead of
several plausible ones, and none when nothing fits.

- **Read-only by construction.** Jev answers typed questions and returns
  probabilities. It cannot call tools, run commands, edit files or generate
  code, and a `Choice` answer can only name an option that was sent to it.
- **Decisions live in code.** The threshold, the fallback and what gets loaded
  are decided by one Python script, not by a prompt.
- **Fails open.** A Jev error, a timeout or a missing API key yields a
  `fallback` result and the normal skill selection runs.
- **No dependencies.** Python 3.9+ standard library only.

## Contents

- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Commands](#commands)
- [Automatic mode](#automatic-mode)
- [State directory](#state-directory)
- [Configuration](#configuration)
- [Validation](#validation)
- [Tuning](#tuning)
- [Privacy and cost](#privacy-and-cost)
- [Measured behaviour](#measured-behaviour)
- [Limitations](#limitations)
- [Development](#development)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## How it works

Routing takes two requests to `POST https://api.typesafe.ai/v1/systemone`. The
design follows TypeSafe's
[Skill suggestion cookbook](https://docs.typesafe.ai/cookbooks/skill_suggestion.md).
The state sent with both requests is `{"request": "<the user's words>"}`.

1. **Rank.** One `Choice` question over every skill name, with each skill's
   one-line description as that option's criteria. The same request carries
   four `Noul` (yes/no probability) questions about the request itself: three
   ask whether an action is wanted rather than an explanation, and one asks
   whether a specific tool, format or method is named.
2. **Verify.** The top three candidates are sent again, now with their full
   description and the opening of their `SKILL.md`. One `Choice` asks which of
   them is right, and one `Noul` per candidate (`fits`) asks whether that skill
   does the specific thing the request asks for.

The result is decided by this table:

| Condition | Result |
|---|---|
| The request does not call for a skill (`action` < 0.30 and `named` < 0.50) | `None`. The second request is skipped. |
| No candidate has `fits` >= 0.70 | `None`. |
| One or more candidates have `fits` >= 0.70 | Load the one the verify `Choice` rates highest among them. |
| Jev error, timeout, missing API key | `fallback`, with the reason. |

The reported confidence is the `fits` probability of the chosen skill: how
likely it is that the skill does what the request asks. It is not the
`confidence` field of a `Choice` answer, and it is not the ranking probability,
which lookalike skills split between them.

### Large skill libraries

A `Choice` accepts at most 255 options, and a question at most 32k tokens (64k
per request). While the directory fits, ranking is a single request. Beyond
that, skills are packed by domain (security, testing, debugging-performance,
review-refactoring, infra-cicd, architecture-data, language-runtime,
ml-data-science, docs-content, agent-workflow, general) into as few groups as
fit. Each group is ranked in a parallel request, and the two leaders of every
group go to the verify request, which picks the final winner.

`index` prints how many ranking requests the current directory needs.

## Requirements

- Python 3.9 or newer (`python3` on `PATH`)
- A TypeSafe API key in the environment as `TYPESAFE_API_KEY`
- Claude Code, for the skill itself and for automatic mode

## Installation

Copy the skill directory into Claude Code's personal skills directory:

```
~/.claude/skills/skill-router/
├── LICENSE
├── README.md
├── SKILL.md
├── references/design.md
└── scripts/
    ├── skill_router.py
    └── test_skill_router.py
```

If you have the packaged archive, it unpacks to that layout:

```bash
unzip skill-router.skill -d ~/.claude/skills/
```

Then run the one-time setup:

```bash
python3 ~/.claude/skills/skill-router/scripts/skill_router.py setup
```

`setup` copies the script to the [state directory](#state-directory) (a stable
path for the hook and for the commands below), scans the installed skills,
writes the index, creates the validation cases, and prints whether automatic
routing is on. It never enables automatic routing.

Start a new Claude Code session to see the skill as `/skill-router`.

### Completing the index

The scan reads skills that exist as files: personal skills and commands
(`~/.claude/skills`, `~/.claude/commands`), project ones (`.claude/skills`,
`.claude/commands`), and the skills and commands of enabled plugins. Skills with
`disable-model-invocation: true` are skipped.

Built-in skills and skills provided by MCP servers are not files, so the scan
cannot see them. Add them to `extra-skills.json`, and remove indexed skills the
session cannot load through `overrides.json` (both described under
[State directory](#state-directory)). The easiest way is to ask the agent:
"set up the skill router and validate it". It compares the index with its
own skill listing in both directions.

## Quick start

Route one request and show each candidate's scores:

```bash
python3 ~/.claude/skill-router/skill_router.py route "The GitHub Actions test job on my PR is red and I cannot reproduce it locally. Find out why and fix it." --explain
```

The output has this shape (the numbers are illustrative):

```
skill: oh-my-claudecode:fix-ci
confidence: 97%
decision: load (match; 412 ms)
gate: {'action': 0.71, 'named': 0.42}
  {'name': 'oh-my-claudecode:fix-ci', 'rank': 0.93, 'which': 0.99, 'fits': 0.97}
  ...
```

A request nothing matches:

```
skill: None
confidence: n/a
decision: fallback (request does not call for a skill; 214 ms)
```

Inside Claude Code, ask in plain words:

- "jev route this: the test job on my PR is red, find out why and fix it"
- "which skill should handle this?"
- `/skill-router <request>`

On `decision: load` the agent loads that one skill, says so in one line
(`Skill: <name> (Jev confidence 97%)`), and does the task. On
`decision: fallback` it selects skills as usual. The `best candidate` printed on
a fallback line is for diagnosis and is not loaded.

## Commands

All commands take the form
`python3 ~/.claude/skill-router/skill_router.py [global options] <command>`.

| Command | What it does |
|---|---|
| `setup` | Install the script into the state directory, build the index, create the validation cases, print the routing state. |
| `index` | Rebuild the skill index for the current workspace. |
| `list [--domain D]` | Print the directory as `name [domain]: one-line purpose`. |
| `route "<request>" [--explain] [--json]` | Route one request. `--explain` adds the gate values and candidate scores; `--json` prints the full result. |
| `validate [--cases FILE]` | Route the validation cases and print a Markdown table with pass/fail. |
| `auto on [--scope S]` | Register the `UserPromptSubmit` hook in one scope (`local` by default). |
| `auto off [--scope S]` | Remove the hook. Without `--scope` it is removed from every scope. |
| `auto status` | Print whether automatic routing is on, in which scopes, and whether the API key is present. |
| `hook` | The hook entry point. Reads a `UserPromptSubmit` event on stdin; not meant to be run by hand. |

Global options, placed before the command:

| Option | Meaning |
|---|---|
| `--project DIR` | Workspace whose project skills and settings apply. Default: `CLAUDE_PROJECT_DIR`, else the current directory. |
| `--timeout-ms N` | Deadline for one route. Default: `SKILL_ROUTER_TIMEOUT_MS`, else 2000. |

Every command exits 0 for a routing outcome, including a fallback, so callers
can treat the output as advice.

## Automatic mode

Automatic mode is off by default. When on, a `UserPromptSubmit` hook routes
every prompt you type and, on a match of 70% or more, adds one note to that turn:

```
<skill-router>
Jev matched this request to the skill `oh-my-claudecode:fix-ci` (confidence 97%). If it
directly fits what the user asked for, load it with the Skill tool before starting and say
so in one short line: "Skill: oh-my-claudecode:fix-ci (Jev confidence 97%)". Ignore this
if it does not fit what the user actually asked for.
</skill-router>
```

On a fallback the hook prints nothing and the turn proceeds untouched. It also
stays silent for slash commands, prompts shorter than 12 characters, prompts
that start with `!` or `#`, and prompts that were not typed by the user
(scheduled wakeups, system prompts).

Enable it for this workspace (written to `.claude/settings.local.json`):

```bash
python3 ~/.claude/skill-router/skill_router.py auto on
```

Disable it everywhere:

```bash
python3 ~/.claude/skill-router/skill_router.py auto off
```

Check the state:

```bash
python3 ~/.claude/skill-router/skill_router.py auto status
```

Scopes for `auto on --scope <scope>`:

| Scope | Settings file | Applies to |
|---|---|---|
| `local` (default) | `<project>/.claude/settings.local.json` | This workspace, this user |
| `project` | `<project>/.claude/settings.json` | This workspace, everyone who shares the file |
| `user` | `~/.claude/settings.json` | Every workspace |

The entry it adds looks like this, and `auto off` removes exactly this entry and
nothing else:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "/usr/bin/python3 ~/.claude/skill-router/skill_router.py hook",
            "timeout": 5
          }
        ]
      }
    ]
  }
}
```

(The real entry holds absolute paths.) The settings file is rewritten atomically
and keeps its permissions. A settings file that is not strict JSON is left
untouched and the command prints the hook to add by hand.

The change applies to sessions started after it. `/hooks` shows whether a
running session has the hook.

## State directory

Everything the router writes lives in one directory:

- `$SKILL_ROUTER_HOME` if set, otherwise
- `$CLAUDE_CONFIG_DIR/skill-router` if `CLAUDE_CONFIG_DIR` is set, otherwise
- `~/.claude/skill-router`

| File | Written by | Purpose |
|---|---|---|
| `skill_router.py` | `setup`, `auto on` | Installed copy of the script. The hook and the documented commands point here, so they survive a move or update of the skill directory. Re-run `setup` after updating the skill. |
| `index-<hash>.json` | `index`, and any command when the index is stale | The skill directory of one workspace: name, one-line description, full description, the opening of `SKILL.md`, domain, and the ranking groups. `<hash>` is the first 12 hex digits of the SHA-256 of the workspace path. |
| `extra-skills.json` | you | Skills the file scan cannot see. A JSON array of `{"name": "...", "description": "..."}`. |
| `overrides.json` | you | A JSON object keyed by skill name. A string replaces that skill's one-line description for routing; `null` removes the skill from the directory. |
| `validation-cases.json` | `setup`, then you | The validation requests and their accepted answers. |
| `route.jsonl` | `route`, `hook` | One line per decision: timestamp, mode, decision, skill, confidence, reason, latency, tokens, model, and a hash and length of the request. The request text is not stored. Halved when it passes 1 MiB. |

The index is rebuilt automatically when one of its inputs changes: a plugin
registry, a settings file, a skills or commands directory, `extra-skills.json`
or `overrides.json`. Editing a single `SKILL.md` in place does not change a
directory's modification time, so run `index` after doing that.

Example `extra-skills.json`:

```json
[
  {"name": "code-review", "description": "Review the current diff or a PR for correctness bugs."},
  {"name": "security-review", "description": "Complete a security review of the pending changes on the current branch."}
]
```

Example `overrides.json`:

```json
{
  "some-plugin:generic-skill": "Build an already-agreed, multi-step change end to end. Not for one-line edits.",
  "some-plugin:unloadable-skill": null
}
```

Deleting the state directory resets the router. Run `auto off` first if
automatic mode is on, so that no settings file keeps a hook that points at a
missing script.

## Configuration

| Environment variable | Default | Meaning |
|---|---|---|
| `TYPESAFE_API_KEY` | (required) | Bearer token for the TypeSafe API. Read at call time; never printed or logged. |
| `SKILL_ROUTER_TIMEOUT_MS` | `2000` | Deadline for a whole route, both requests included. Past it the result is a fallback. |
| `SKILL_ROUTER_MODEL` | `jev-latest` | Model name or alias. The alias moves with releases; pin a version such as `jev-1.14.0` if you depend on exact scores. |
| `SKILL_ROUTER_ENDPOINT` | `https://api.typesafe.ai/v1/systemone` | System One endpoint. Used by the tests to point at a local server. |
| `SKILL_ROUTER_HOME` | see [State directory](#state-directory) | Where state is kept. |
| `CLAUDE_CONFIG_DIR` | `~/.claude` | Claude Code's configuration directory. |
| `CLAUDE_PROJECT_DIR` | current directory | The workspace. Claude Code sets it for hooks. |
| `CLAUDE_CODE_PLUGIN_CACHE_DIR` | — | Extra location to look for the plugin registry. Other registries are found through the install paths they record. |

Fixed values (constants at the top of the script):

| Constant | Value | Meaning |
|---|---|---|
| `LOAD_THRESHOLD` | 0.70 | Minimum `fits` probability to load a skill. |
| `ACTION_THRESHOLD` / `NAMED_THRESHOLD` | 0.30 / 0.50 | The request gate, taken from the cookbook. |
| `MAX_CHOICE_OPTIONS` | 255 | API limit on options per `Choice`. |
| `QUESTION_TOKEN_BUDGET` | 24,000 | Estimated-token budget per ranking question (the API limit is 32k). |
| `ONE_LINE_CHARS` | 160 | Length of the one-line description used for ranking. |
| `REQUEST_CHARS` | 4,000 | Characters of the request that are sent. |

## Validation

`validation-cases.json` holds ten requests: feature implementation, debugging,
refactoring, unit/integration testing, PR review, security audit, performance
optimization, API/schema design, CI/CD troubleshooting, and one out-of-scope
request that must return `None`. Replace any of them with requests from your own
work.

Each case has an `accept` list:

```json
{
  "category": "CI/CD troubleshooting",
  "request": "The GitHub Actions test job on my pull request is red ...",
  "accept": ["oh-my-claudecode:fix-ci", "pup:dd-unblock-pr"]
}
```

- A list of skill names: any of them is a correct load.
- `[]`: loading nothing is the only correct outcome.
- A list that also contains `"None"`: declining is correct too. Use it only when
  no indexed skill is made for that category.
- `null`: not graded yet.

Fill in `accept` **before** running the validation. Deciding after seeing the
results grades the router against itself.

```bash
python3 ~/.claude/skill-router/skill_router.py validate
```

The output is a Markdown table (request, selected skill, confidence,
correctness), a summary line, the accepted answers, and for each failure the
candidates with their scores and current one-line descriptions.

| Verdict | Meaning |
|---|---|
| `pass` | The selected skill is accepted, or nothing was loaded and that is accepted. |
| `fail (wrong)` | A skill outside the accepted list would have been loaded. This is the costly kind. |
| `fail (miss)` | The router declined although a skill fits. The normal selection still runs. |
| `fail (error)` | Jev was unreachable or too slow. |
| `unjudged` | `accept` is `null`. |

A pass within a few points of 70% can flip between runs.

## Tuning

When a result looks wrong, check in this order and prefer fixing the directory
over changing the questions:

1. **Is the right skill in `list`, and is the wrong one loadable at all?** Add it
   to `extra-skills.json` or remove it with `null` in `overrides.json`.
2. **Does the one-line description say what the skill does?** Descriptions that
   route well state what the skill does, to what, and what it produces. Ones
   that route badly open with a slogan or the plugin's own vocabulary. A
   description that fits every coding request ("carry a task through to working
   code") wins requests it should not; state its scope and the nearby case it is
   not for. Try a new wording through `overrides.json`, run `index`, and
   validate again on requests you did not tune it on.
3. **`route --explain`.** `gate` shows whether the request was stopped before
   verification; `rank` is the first request's probability; `which` and `fits`
   come from the second.

[`references/design.md`](references/design.md) explains each number and which
changes are safe. Do not fit the thresholds to a handful of validation cases.

## Privacy and cost

Each route sends to `api.typesafe.ai`:

- the request text, up to 4,000 characters;
- every indexed skill's name and one-line description;
- for the few finalists, the full description and the first 700 characters of
  their `SKILL.md`.

Nothing else leaves the machine, and the local log stores a hash of the request
rather than its text. **Automatic mode sends every prompt you type**, which is
why it is off by default.

Jev 1.14 is priced per input token ($0.042 per million at the time of writing;
output is free). With about 150 skills a route is about 9,000 tokens, which is
well under a tenth of a cent, and a ten-case validation run is under half a
cent. See [TypeSafe's model page](https://docs.typesafe.ai/models.md) for
current prices and data handling.

## Measured behaviour

One machine, one library, `jev-1.14.0`, 2026-12-05. Treat these as an example,
not a benchmark.

- **Library:** 152 to 156 skills, ranked in a single request.
- **Accuracy:** 30 requests whose accepted answers were fixed before routing:
  27 pass, 3 wrong loads, 0 misses. The ten validation categories above were
  10/10. All three wrong loads came from skills whose descriptions fit almost
  any request; replacing two descriptions fixed one of them and moved the
  other two to the next equally generic skill.
- **Latency:** median about 0.4 s for a route with both requests, about 0.25 s
  when the gate stops it, about 0.05 s for a prompt the hook skips. The second
  request reuses the first one's connection.
- **Partitioned mode:** forcing 4 groups on the same library gave the same
  selections at similar latency.

## Limitations

- **The directory is only as good as its descriptions.** Generic "do the task"
  skills attract requests they should not, and a skill with no description
  cannot be routed to.
- **Scope and complexity are not judged separately.** A heavyweight workflow
  skill can be selected for a one-line edit unless its description says it is
  not for that.
- **Skills that are not files need manual entries**, and what a session can
  load may differ from what is on disk. `extra-skills.json` and `overrides.json`
  exist to reconcile the two.
- **Scores near the threshold are not stable** across runs or model releases.
- **Token counts are estimated** as UTF-8 bytes / 3, on the safe side of the
  API limits.
- **No retries.** A failed request is a fallback, by design.
- **macOS and Linux.** Windows is untested.

## Development

The script is a single file with type hints and docstrings. The tests run
offline against a local HTTP server that speaks the System One wire format, so
the real client code (headers, keep-alive, timeouts, error handling) is
exercised without an API key:

```bash
cd ~/.claude/skills/skill-router/scripts
uv run --with pytest pytest -q test_skill_router.py
```

Lint and type-check:

```bash
uvx ruff check --line-length 88 --select E,F,W,I,B,UP,SIM --target-version py39 .
```

```bash
uvx mypy --python-version 3.10 --ignore-missing-imports skill_router.py
```

When you change how skills are scanned or how the index is laid out, bump
`INDEX_VERSION` so cached indexes are rebuilt.

Layout:

| Path | Contents |
|---|---|
| `README.md` | This file. |
| `SKILL.md` | Instructions the agent follows: routing, setup, validation, automatic mode. |
| `references/design.md` | The decision table, the questions, limits, and how to change them safely. |
| `scripts/skill_router.py` | Index, routing, validation, hook, settings edit. |
| `scripts/test_skill_router.py` | Offline tests. |
| `LICENSE` | Apache License 2.0. |

## Acknowledgements

The two-request design, the gate questions and their thresholds come from
TypeSafe's [Skill suggestion cookbook](https://docs.typesafe.ai/cookbooks/skill_suggestion.md).

## License

Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
The full text is in [`LICENSE`](LICENSE), and each source file carries
`SPDX-License-Identifier: Apache-2.0`.
