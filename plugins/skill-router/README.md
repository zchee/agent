# skill-router

A skill router for [Claude Code](https://code.claude.com/) and
[Google Antigravity](https://antigravity.google/) (`agy`). Given an engineering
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
- **Four providers.** Jev is called at TypeSafe or through OpenRouter, and
  Google's `gemini-decision-2` through the Gemini Decisions API or through
  the Decisions API preview on Vertex AI, with
  the same questions and the same decision.
- **No dependencies.** Python 3.9+ standard library only.

## Contents

- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Providers](#providers)
- [Models](#models)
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

Routing takes two requests to a System One endpoint:
`POST https://api.typesafe.ai/v1/systemone`, or
`POST https://openrouter.ai/api/v1/systemone` when
[OpenRouter is the provider](#providers), or
`POST https://generativelanguage.googleapis.com/v1beta/decisions` when Gemini
is, or
`POST https://aiplatform.googleapis.com/v1beta1/projects/<project>/locations/global/decisions`
when Vertex AI is. The design follows TypeSafe's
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
| Jev error, timeout, missing API key, unknown provider | `fallback`, with the reason. |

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
- A TypeSafe API key in the environment as `TYPESAFE_API_KEY`, an OpenRouter
  API key as `OPENROUTER_API_KEY`, or a Gemini API key as `GEMINI_API_KEY` or `GOOGLE_API_KEY`;
  for Vertex AI, a Google Cloud project allowlisted for the Decisions API
  preview and `gcloud` logged in to an account with `aiplatform.endpoints.predict`
  on it
- Claude Code or Google Antigravity (`agy`), for the skill itself and for
  automatic mode

## Installation

### Claude Code

The skill ships as a Claude Code plugin in the `zchee-agent` marketplace, whose
manifest is `.claude-plugin/marketplace.json` at the root of the
[zchee/agent](https://github.com/zchee/agent) repository. In a session:

```
/plugin install skill-router --marketplace zchee/agent
```

Or from a shell, with a local checkout of the repository as the marketplace:

```bash
claude plugin marketplace add /path/to/agent
claude plugin install skill-router@zchee-agent
```

Start a new Claude Code session to see the skill as
`/skill-router:skill-router`.

### Antigravity (`agy`)

Antigravity does not use custom local `marketplace.json` catalogs; it registers
plugin directories with `plugins.json`. To load only `skill-router` from a
checkout of [zchee/agent](https://github.com/zchee/agent), add `.agents/plugins.json`
in a workspace (or `~/.gemini/config/plugins.json` globally):

```json
{
  "entries": [
    {
      "path": "plugins",
      "include_only": [
        "skill-router"
      ]
    }
  ]
}
```

Or install the plugin directory directly:

```bash
agy plugin install /path/to/agent/plugins/skill-router
```

In Antigravity, the skill is invoked as `/skill-router`.

### One-time setup

Run the one-time setup from the root of a checkout (pass `--host agy` if needed):

```bash
python3 plugins/skill-router/skills/skill-router/scripts/skill_router.py setup
```

Without a checkout, start a new session and ask the agent to "set up the skill
router"; it runs the installed copy of the script.

`setup` copies the script to the [state directory](#state-directory) (a stable
path for the hook and for the commands below), scans the installed skills,
writes the index, creates the validation cases, and prints whether automatic
routing is on. It never enables automatic routing.

### Completing the index

On Claude Code, the scan reads skills that exist as files: personal skills and
commands (`~/.claude/skills`, `~/.claude/commands`), project ones
(`.claude/skills`, `.claude/commands`), and the skills and commands of enabled
plugins. Skills with `disable-model-invocation: true` are skipped.

On Antigravity, the scan reads workspace `.agents/skills`, `.agents/skills.json`,
`.agents/plugins`, and `.agents/plugins.json` (plus `.agent`, `_agents`, and
`_agent`), along with `~/.gemini/config/skills`,
`~/.gemini/antigravity-cli/skills`, `~/.gemini/config/plugins`,
`~/.gemini/config/skills.json`, and `~/.gemini/config/plugins.json`. Enabled
state is read from `agy plugin list --json` during interactive scans (never from
`config.json`).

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
provider: typesafe; model: jev-1.14.0; requested: jev-latest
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
- `/skill-router:skill-router <request>`

On `decision: load` the agent loads that one skill, says so in one line
(`Skill: <name> (Jev confidence 97%)`), and does the task. On
`decision: fallback` it selects skills as usual. The `best candidate` printed on
a fallback line is for diagnosis and is not loaded.

## Providers

Jev is served by TypeSafe and by OpenRouter, whose System One endpoint accepts
the same request and returns the same response
([OpenRouter's guide](https://openrouter.ai/docs/guides/community/typesafe-sdk)).
The router sends the same two requests to either one.

Google's [Decisions API](https://aistudio.google.com/docs/decisions-api) serves
decision models of its own, `gemini-decision-2` (the default here) and
`gemini-decision-1`, through the Generative Language API. They ask the same
`choice` and `noul` questions and return the same answers, in a different
envelope, which the script translates in both directions (see
`references/design.md`).

Google Cloud serves the same Decisions API on Vertex AI as an allowlisted
preview, with the same request and response schema. It accepts
`gemini-decision-2` (the default here) and the earlier preview IDs
`gemini-decision-exp2` (Gemini Decision 2) and `gemini-decision-exp` (Gemini
Decision 1); all three answered a route on 2026-12-18. It is reached through
the `global` location of one project, with a Google Cloud OAuth access token
instead of an API key. The Generative Language API does not serve the two
preview IDs: its list held `gemini-decision-1` and `gemini-decision-2` on
2026-12-18.

| Provider | API key | Endpoint | Billed by |
|---|---|---|---|
| `typesafe` | `TYPESAFE_API_KEY` | `https://api.typesafe.ai/v1/systemone` | TypeSafe |
| `openrouter` | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1/systemone` | OpenRouter |
| `gemini` | `GEMINI_API_KEY`, else `GOOGLE_API_KEY` | `https://generativelanguage.googleapis.com/v1beta/decisions` | the key's Google Cloud project |
| `vertex` | `SKILL_ROUTER_VERTEX_ACCESS_TOKEN`, else the output of `gcloud auth print-access-token` | `https://aiplatform.googleapis.com/v1beta1/projects/<project>/locations/global/decisions` | not billed during the preview |

The provider is chosen in this order:

1. `--provider NAME` on the command line;
2. `SKILL_ROUTER_PROVIDER` in the environment;
3. the first of `typesafe` and `openrouter` whose API key is set, so a machine
   that has both keys keeps calling TypeSafe;
4. `typesafe`, when neither key is set (the route then falls back with
   `TYPESAFE_API_KEY is not set`).

`gemini` and `vertex` are used only when they are named in step 1 or 2.
`GEMINI_API_KEY`, `GOOGLE_API_KEY` and `GOOGLE_CLOUD_PROJECT` are often set for
other Google tools, and their presence alone must not send your prompts and
skill directory to Google.

The key is read from `GEMINI_API_KEY`, and from `GOOGLE_API_KEY` when that is
unset or empty. Google's SDKs prefer `GOOGLE_API_KEY` when both are set; this
script does the opposite, because `GOOGLE_API_KEY` is often a key for other
Google APIs that the Gemini API rejects with `API_KEY_INVALID`. `auto status`
names the variable the key was read from.

For `vertex`, the project in the endpoint is read from
`SKILL_ROUTER_VERTEX_PROJECT`, else `GOOGLE_CLOUD_PROJECT`; gcloud's own default
project is not consulted, because asking gcloud for it would cost another
subprocess on every route. A value that is not a project ID or a project number
is refused before anything is sent. The token comes from
`SKILL_ROUTER_VERTEX_ACCESS_TOKEN` when it is set, else from running
`gcloud auth print-access-token` once per route (the account gcloud is logged
in as, as in Google's guide for the preview). The token is used for that
route's requests and dropped; it is never written to the state directory, the
log or the output. A token in the variable expires after about an hour, so the
variable suits a one-off run, not automatic mode. When neither the variable nor
`gcloud` is available (the hook's `PATH` is not always your shell's), the route
falls back with the reason. A key or token holding whitespace or a control
character is refused before it is sent, for every provider.
`SKILL_ROUTER_ENDPOINT` is refused for `vertex` unless it is a loopback address
or an `https` host under `googleapis.com`: the token is the account's
`cloud-platform` credential, and a variable left pointing at a mock or another
vendor must not receive it. `auto status` prints the project and where the token
would come from, without fetching one.

Route one request through OpenRouter:

```bash
python3 ~/.claude/skill-router/skill_router.py --provider openrouter route "Review PR #482 for correctness bugs before I merge it." --explain
```

Route one request through Gemini:

```bash
python3 ~/.claude/skill-router/skill_router.py --provider gemini route "Review PR #482 for correctness bugs before I merge it." --explain
```

Route one request through Vertex AI (replace the project ID with your
allowlisted project):

```bash
SKILL_ROUTER_VERTEX_PROJECT=my-allowlisted-project python3 ~/.claude/skill-router/skill_router.py --provider vertex route "Review PR #482 for correctness bugs before I merge it." --explain
```

Only the chosen provider's key is sent, and only to that provider's endpoint.
The exception is `SKILL_ROUTER_ENDPOINT`: when it is set, the chosen provider's
key goes to that address instead (for `vertex`, only a loopback address or an
`https` `googleapis.com` host is accepted).

A provider name the script does not know is handled in two ways. In
`SKILL_ROUTER_PROVIDER`, or in a registered hook command, it is a fallback with
the reason `unknown provider '<name>', expected typesafe, openrouter, gemini or vertex`, so a
typo cannot block a prompt. Given as `--provider` to any other command it is a
usage error and the command exits with status 2.

Differences that are visible to you:

- **Model names.** The two Jev providers spell a pinned version differently,
  OpenRouter serves more models, Gemini serves `gemini-decision-2` and
  `gemini-decision-1`, and Vertex AI serves `gemini-decision-2`,
  `gemini-decision-exp2` and `gemini-decision-exp`, not Jev. A model name the
  chosen Google API does not serve (`gemini-decision-1` on Vertex AI, a `-exp`
  ID on Gemini) is an `http 4xx` fallback on every route. See [Models](#models).
- **Latency.** OpenRouter is one more hop. On 2026-12-06 the same request
  from the same machine took 417 to 455 ms at TypeSafe (five routes) and 742 to
  1,017 ms through OpenRouter (six routes), both inside the default 2000 ms
  deadline. Through Gemini a full route took 828 ms median and 951 ms at most
  (ten validation routes, 2026-12-11). Through Vertex AI a route took 0.8 to
  1.7 s when the previous one was a few minutes old, the `gcloud auth
  print-access-token` fetch (about 0.3 s) included; the first route after
  about 20 idle minutes took 2.7 s (token 0.6 s, first request 1.7 s), and
  every such route had fallen back at a 2000 ms deadline (2026-12-14, macOS).
  Vertex AI therefore defaults to a 4000 ms deadline.
- **Model name in the answer.** The Decisions API's response names no model, on
  Gemini and on Vertex AI, so `route --explain` prints only the name that was
  asked for.
- **Cost.** OpenRouter returns the price of each call in `usage.cost`. The
  router adds the two requests up and shows the sum in `route --explain`, in
  the `validate` summary, in `--json` and in the log. TypeSafe, Gemini and
  Vertex AI report tokens only.
- **Errors.** When a provider answers with an error (for Gemini, also a
  request blocked by its safety filter, HTTP 400; for Vertex AI, `404` when the
  project or the model ID is not activated for the preview, `403` without
  `aiplatform.endpoints.predict`, `429` over the per-model quota, `401` when the
  token in `SKILL_ROUTER_VERTEX_ACCESS_TOKEN` has expired), its own message follows
  the reason, for example
  `jev unavailable (http 400): Model typesafe/jev-1.14.0 does not exist`. The
  message is printed, and returned by `--json` as `detail`. It is not written
  to the log, because a provider may quote the request in it.

## Models

TypeSafe and OpenRouter default to the alias `jev-latest`, which moves with
releases. Gemini and Vertex AI default to `gemini-decision-2`, the newest
decision model on both on 2026-12-18. To compare it with Gemini Decision 1, set
`SKILL_ROUTER_GEMINI_MODEL=gemini-decision-1` or
`SKILL_ROUTER_VERTEX_MODEL=gemini-decision-exp`.
List the names a provider accepts:

```bash
python3 ~/.claude/skill-router/skill_router.py models
```

```bash
python3 ~/.claude/skill-router/skill_router.py --provider openrouter models
```

The output is one line per model, sorted by name, after a line that names the
provider and the model currently selected. On 2026-12-06 the two commands
printed (OpenRouter's 47 lines are shortened here):

```
provider: typesafe; selected model: jev-latest
jev-latest   2026-10-22T02:00:00+00:00; The latest iteration of TypeSafe's System One Model: Jev
jev-preview  2026-10-14T20:14:00+00:00; Preview the next version of Jev before it gets promoted to jev-latest. Most of the time this is the same as jev-latest
```

```
provider: openrouter; selected model: jev-latest
baseten/joey-1                              Baseten: Joey 1; $0.01 per Mtok
liquid/d1.2                                 LiquidAI: d1.2; $0.02 per Mtok
typesafe/jev-1.13                           TypeSafe: Jev 1.13; $0.042 per Mtok
typesafe/jev-1.14                           TypeSafe: Jev 1.14; $0.042 per Mtok
~typesafe/jev-latest                        TypeSafe: Jev Latest; $0.042 per Mtok
```

`models` needs the selected provider's API key. TypeSafe's list comes from
`GET /v1/models`; OpenRouter's from its Models API, limited to the models one of
its Decisions APIs serves, with the price per million input tokens; Gemini's
from `GET /v1beta/models`, limited to the models that serve `createDecision`:

```
provider: gemini; selected model: gemini-decision-2
gemini-decision-1  Gemini Decision 1; gemini-decision-1
gemini-decision-2  Gemini Decision 2; gemini-decision-2
```

Vertex AI documents no model list for the preview, so `--provider vertex models`
prints the three IDs it accepts without a request, and needs neither a
project nor a token:

```
provider: vertex; selected model: gemini-decision-2
gemini-decision-2     Gemini Decision 2
gemini-decision-exp   Gemini Decision 1 (preview)
gemini-decision-exp2  Gemini Decision 2 (preview)
```

Whether your project is activated for a model ID shows only on a route: a
`404` with "publisher model not found" means it is not.

TypeSafe's list held only the two aliases for the account it was run with. The
versioned names on [TypeSafe's model page](https://docs.typesafe.ai/models.md),
`jev-1.14.0` and `jev-1.13.0`, are accepted although the list omits them.

The model is chosen in this order:

1. `--model NAME` on the command line;
2. the provider's own variable, `SKILL_ROUTER_TYPESAFE_MODEL`,
   `SKILL_ROUTER_OPENROUTER_MODEL`, `SKILL_ROUTER_GEMINI_MODEL` or
   `SKILL_ROUTER_VERTEX_MODEL`;
3. `SKILL_ROUTER_MODEL`, which applies to the two Jev providers only: it names
   a Jev version, which Gemini and Vertex AI would reject on every route;
4. the provider's default, `jev-latest` or `gemini-decision-2`.

The name is sent as written, without surrounding whitespace. An empty variable
counts as not set; an empty `--model` is a usage error, except in a hook
command, where it also counts as not set. A name that is longer than 200
characters, starts with `-`, or contains whitespace or control characters is
refused: as a usage error when given with `--model`, as a fallback when it
comes from the environment or from a hook command.

Route one request with a pinned version at each provider:

```bash
python3 ~/.claude/skill-router/skill_router.py --provider typesafe --model jev-1.13.0 route "Review PR #482 for correctness bugs before I merge it." --explain
```

```bash
python3 ~/.claude/skill-router/skill_router.py --provider openrouter --model jev-1.13 route "Review PR #482 for correctness bugs before I merge it." --explain
```

What to know before choosing:

- **The same version has two names.** TypeSafe calls it `jev-1.14.0`;
  OpenRouter calls it `jev-1.14` or `typesafe/jev-1.14`. Each rejects the
  other's spelling with HTTP 400, and then every route is a fallback. To pin a
  version on a machine that uses both providers, set the two per-provider
  variables and leave `SKILL_ROUTER_MODEL` unset.
- **The answer names the model that served it.** TypeSafe resolves `jev-latest`
  and `jev-preview` to a version such as `jev-1.14.0`; OpenRouter reports its
  own name, such as `typesafe/jev-1.14-20261014`. `route --explain` prints that
  name and, when it differs, the name that was asked for.
- **OpenRouter serves decision models of other vendors.** Its System One
  endpoint accepts them by their OpenRouter name, for example `liquid/d1.2`.
  On 2026-12-06 `liquid/d1.2`, `perplexity/pplx-decider-flash-v1.3:free`,
  `microsoft/microsoft-decision-1` and `baseten/joey-1` each answered both
  requests and selected the expected skill for one request over a six-skill
  test library. That shows the format is compatible; it says nothing about
  their accuracy on a real library.
- **The thresholds are Jev's.** The 0.70 load threshold, the gate thresholds
  and the option and token limits were set for Jev. Another model's
  probabilities are calibrated differently, so run `validate` with it before
  relying on it. TypeSafe accepts Jev models only. `gemini-decision-2` passed
  10 of 10 validation cases through both Gemini and Vertex AI, and
  `gemini-decision-1` passed 9 of 10, each with no wrong load (see
  [Measured behaviour](#measured-behaviour)). Google's guide says Gemini
  Decision 2's probabilities differ from Gemini Decision 1's for every question
  type and that thresholds do not carry over between the two, and the model
  behind a preview ID can change during the preview. Run `validate` on your own
  directory before relying on either:
  `SKILL_ROUTER_VERTEX_PROJECT=my-allowlisted-project python3 ~/.claude/skill-router/skill_router.py --provider vertex validate`.
  The router reads no `confidence` field, so the new way Gemini Decision 2
  computes `confidence` on `score` questions does not affect it directly.
- **Another vendor's model sends your data to that vendor.** See
  [Privacy and cost](#privacy-and-cost).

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
| `auto on [--scope S]` | Register the `UserPromptSubmit` hook in one scope (`local` by default). With `--provider` or `--model`, the hook command names them. |
| `auto off [--scope S]` | Remove the hook. Without `--scope` it is removed from every scope. |
| `auto status` | Print whether automatic routing is on and in which scopes, the provider and model this environment selects, and whether the API key is present. |
| `models` | List the models the selected provider offers. Needs that provider's API key. |
| `hook` | The hook entry point. Reads a `UserPromptSubmit` event on stdin; not meant to be run by hand. |

Global options, placed before the command:

| Option | Meaning |
|---|---|
| `--host {claude,agy}` | Agent host whose skills, hooks, and state directory apply. Default: `SKILL_ROUTER_HOST`, else detected from the script path or session environment. |
| `--project DIR` | Workspace whose project skills and settings apply. Default: `CLAUDE_PROJECT_DIR` (on Claude Code), else the current directory. |
| `--timeout-ms N` | Deadline for one route. Default: `SKILL_ROUTER_TIMEOUT_MS`, else 4000 on Vertex AI and 2000 elsewhere. |
| `--provider NAME` | `typesafe`, `openrouter`, `gemini` or `vertex`. Default: see [Providers](#providers). |
| `--model NAME` | Model to ask. Default: see [Models](#models). |

Every command exits 0 for a routing outcome, including a fallback, so callers
can treat the output as advice. `models` exits 1 when the list cannot be
fetched, with the reason on one line.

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

| Host | Scope | Settings file | Applies to |
|---|---|---|---|
| Claude Code | `local` (default) | `<project>/.claude/settings.local.json` | This workspace, this user |
| Claude Code | `project` | `<project>/.claude/settings.json` | This workspace, everyone who shares the file |
| Claude Code | `user` | `~/.claude/settings.json` | Every workspace |
| Antigravity | `project` (default) | `<project>/.agents/hooks.json` | This workspace |
| Antigravity | `user` | `~/.gemini/config/hooks.json` | Every workspace |

On Claude Code, the entry it adds looks like this, and `auto off` removes
exactly this entry and nothing else:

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

On Antigravity, it registers a `PreInvocation` hook group named `skill-router`
that runs on `invocationNum == 0` for human prompts and instructs the agent to
read the matched `SKILL.md` with `read_file`:

```json
{
  "skill-router": {
    "PreInvocation": [
      {
        "type": "command",
        "command": "/usr/bin/python3 ~/.gemini/skill-router/skill_router.py --host=agy hook",
        "timeout": 5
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

The hook chooses the provider and the model by the same rules as every other
command, from the environment Claude Code runs it in. That environment can
differ from the shell in which you ran `auto status`. To fix them regardless of
it, name them when enabling:

```bash
python3 ~/.claude/skill-router/skill_router.py --provider openrouter --model jev-1.14 auto on
```

The registered command then ends in
`--provider=openrouter --model=jev-1.14 hook`. A model is always written
together with a provider, because its name is only valid there: with `--model`
alone, the provider this shell selects is written too. Running `auto on`
without the options writes the command without them again. The API key still
has to be in the hook's environment; `env` in a Claude Code settings file is
one place to set it.

## State directory

Everything the router writes lives in one directory:

- `$SKILL_ROUTER_HOME` if set, otherwise
- `$GEMINI_HOME/skill-router` (default `~/.gemini/skill-router`) on Antigravity, otherwise
- `$CLAUDE_CONFIG_DIR/skill-router` (default `~/.claude/skill-router`) on Claude Code

| File | Written by | Purpose |
|---|---|---|
| `skill_router.py` | `setup`, `auto on` | Installed copy of the script. The hook and the documented commands point here, so they survive a move or update of the skill directory. Re-run `setup` after updating the skill. |
| `index-<hash>.json` | `index`, and any command when the index is stale | The skill directory of one workspace: name, one-line description, full description, the opening of `SKILL.md`, domain, and the ranking groups. `<hash>` is the first 12 hex digits of the SHA-256 of the workspace path. |
| `extra-skills.json` | you | Skills the file scan cannot see. A JSON array of `{"name": "...", "description": "..."}`. |
| `overrides.json` | you | A JSON object keyed by skill name. A string replaces that skill's one-line description for routing; `null` removes the skill from the directory. |
| `validation-cases.json` | `setup`, then you | The validation requests and their accepted answers. |
| `route.jsonl` | `route`, `hook` | One line per decision: timestamp, mode, decision, skill, confidence, reason, latency, tokens, cost (when the provider reports one), provider, the model asked for, the model that answered, and a hash and length of the request. The request text and a provider's error message are not stored. Halved when it passes 1 MiB. |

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
| `TYPESAFE_API_KEY` | (the chosen provider's key is required) | Bearer token for the TypeSafe API. Read at call time; never printed or logged. |
| `OPENROUTER_API_KEY` | (the chosen provider's key is required) | Bearer token for OpenRouter. Read at call time; never printed or logged. |
| `GEMINI_API_KEY` | (the chosen provider's key is required) | API key for the Gemini Decisions API, sent as `x-goog-api-key`. Read at call time; never printed or logged. Its presence alone does not select Gemini. |
| `GOOGLE_API_KEY` | (the chosen provider's key is required) | Read for Gemini when `GEMINI_API_KEY` is unset or empty. Same handling as `GEMINI_API_KEY`. |
| `SKILL_ROUTER_VERTEX_ACCESS_TOKEN` | the output of `gcloud auth print-access-token` | Google Cloud OAuth access token for Vertex AI, sent as `Authorization: Bearer`. Read at call time; never printed or logged. It expires after about an hour. |
| `SKILL_ROUTER_VERTEX_PROJECT` | `GOOGLE_CLOUD_PROJECT` | Project ID or number allowlisted for the Decisions API preview, put in the Vertex AI endpoint. Neither variable selects Vertex AI. |
| `SKILL_ROUTER_PROVIDER` | the first of `typesafe` and `openrouter` whose key is set | `typesafe`, `openrouter`, `gemini` or `vertex`. See [Providers](#providers). |
| `SKILL_ROUTER_TIMEOUT_MS` | `4000` on Vertex AI, `2000` elsewhere | Deadline for a whole route, both requests and the Vertex AI token fetch included. Past it the result is a fallback. It applies to every provider, so keep it under the hook's 5 s timeout. |
| `SKILL_ROUTER_TYPESAFE_MODEL` | — | Model to ask at TypeSafe, for example `jev-1.14.0`. See [Models](#models). |
| `SKILL_ROUTER_OPENROUTER_MODEL` | — | Model to ask at OpenRouter, for example `jev-1.14`. |
| `SKILL_ROUTER_GEMINI_MODEL` | `gemini-decision-2` | Model to ask at Gemini: `gemini-decision-2` or `gemini-decision-1`. |
| `SKILL_ROUTER_VERTEX_MODEL` | `gemini-decision-2` | Model to ask at Vertex AI: `gemini-decision-2`, `gemini-decision-exp2` or `gemini-decision-exp`. |
| `SKILL_ROUTER_MODEL` | `jev-latest` | Model for a Jev provider (TypeSafe, OpenRouter) whose own variable is not set; Gemini and Vertex AI ignore it. The default alias moves with releases; pin a version if you depend on exact scores. |
| `SKILL_ROUTER_ENDPOINT` | the provider's endpoint | Endpoint that replaces the chosen provider's own, in that provider's format, whole (for Vertex AI, the project is then not read). Used by the tests to point at a local server. |
| `SKILL_ROUTER_HOME` | see [State directory](#state-directory) | Where state is kept. |
| `SKILL_ROUTER_HOST` | auto-detected | `claude` or `agy` (`antigravity` alias accepted). |
| `GEMINI_HOME` | `~/.gemini` | Antigravity's root directory. |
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

[`references/design.md`](skills/skill-router/references/design.md) explains each number and which
changes are safe. Do not fit the thresholds to a handful of validation cases.

## Privacy and cost

Each route sends to the provider, `api.typesafe.ai`, `openrouter.ai`,
`generativelanguage.googleapis.com` or `aiplatform.googleapis.com`:

- the request text, up to 4,000 characters;
- every indexed skill's name and one-line description;
- for the few finalists, the full description and the first 700 characters of
  their `SKILL.md`.

Nothing else leaves the machine, and the local log stores a hash of the request
rather than its text. **Automatic mode sends every prompt you type**, which is
why it is off by default.

OpenRouter passes the request on to the vendor of the selected model, which
is TypeSafe for Jev. With `openrouter`, both OpenRouter and that vendor receive
it, and both data policies apply. Selecting another vendor's model therefore
sends the request and the skill directory to that vendor.

With `gemini`, Google receives the request and the directory, and the call is
billed to the Google Cloud project that owns the key. Google's
[pricing page](https://aistudio.google.com/docs/pricing) lists
`gemini-decision-1` at $0.10 per million input tokens on the paid tier and free
of charge on the free tier (check it for `gemini-decision-2`, the default), and
states that free-tier content is used to improve
Google's products and paid-tier content is not. Know which tier the key's
project is on before turning automatic mode on with it.

With `vertex`, Google receives the request and the directory through your
project. Inference is not billed during the preview. The preview's terms say
not to send proprietary, sensitive or other confidential data, and to use the
models for testing and evaluation only, not for production traffic. Automatic
mode sends every prompt you type, so turning it on with `vertex` sends all of
them under those terms; prefer `route` and `validate` runs on requests you
choose. Each model ID has its own quota (300 queries per minute per project for
`gemini-decision-exp2` when the guide was written), and a route uses up to one
query per ranking group plus one.

Jev 1.14 is priced per input token ($0.042 per million at the time of writing;
output is free). With about 150 skills a route is about 9,000 tokens, which is
well under a tenth of a cent, and a ten-case validation run is under half a
cent. See [TypeSafe's model page](https://docs.typesafe.ai/models.md) for
current prices and data handling.

OpenRouter listed the same price for Jev 1.14 on 2026-12-06, and a route of
9,346 tokens through it was charged $0.000393. See
[OpenRouter's model page](https://openrouter.ai/typesafe/jev-1.14) for its
current price.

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
- **Through OpenRouter** (2026-12-06, answered by `typesafe/jev-1.14-20261014`):
  one CI-troubleshooting request routed six times through OpenRouter and five
  times at TypeSafe selected the same skill at 97% confidence every time. The
  `fits` of the other candidates stayed within 0.06 across all eleven runs,
  and varied as much between runs at one provider as between the two. The
  token counts were identical. A full route took 742 to 1,017 ms against 417
  to 455 ms at TypeSafe; a route stopped at the gate took 462 ms against
  264 ms (one run each).

- **Through Gemini** (2026-12-11, `gemini-decision-1`, 182 skills in one
  ranking request): the ten validation cases gave 9 passes, 0 wrong loads and
  1 miss. The miss was the Go feature-implementation case, whose best candidate
  reached 0.49 against the 0.70 threshold. The refactoring case passed at 0.72,
  close enough to the threshold to flip between runs. A full route took 828 ms
  median and 951 ms at most; the ten routes used 87,765 input tokens.

- **`gemini-decision-2` through Gemini and Vertex AI** (2026-12-18, one
  ranking request): both gave 10 passes, 0 wrong loads and 0 misses, with the
  same confidences case by case. The Go feature-implementation case that
  `gemini-decision-1` missed loaded at 0.85; the refactoring case fell back at
  0.41. Through Gemini a route took 963 ms median and 1,410 ms at most. Through
  Vertex AI, at the default 4,000 ms deadline, 1,576 ms median and 1,777 ms at
  most; an earlier run whose first route was cold took 4,131 ms on that route,
  which would have fallen back at the default deadline. Each run used 89,915
  input tokens.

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
- **Jev and Gemini were measured.** The thresholds were set for Jev; Gemini
  and Vertex AI were checked with the ten validation cases only. Other vendors'
  models on
  OpenRouter were checked for format compatibility only.
- **OpenRouter was checked with one library.** A directory that fits one ranking
  request (about 9k tokens) works. The split into parallel groups and the
  255-option and 32k-token limits were not exercised through OpenRouter.
- **macOS and Linux.** Windows is untested.

## Development

The script is a single file with type hints and docstrings. The tests run
offline against a local HTTP server that speaks the System One wire format, so
the real client code (headers, keep-alive, timeouts, error handling) is
exercised without an API key:

```bash
cd plugins/skill-router/skills/skill-router/scripts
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

Layout, relative to `plugins/skill-router/`:

| Path | Contents |
|---|---|
| `.claude-plugin/plugin.json` | Claude Code plugin manifest; the plugin's version is set here. |
| `.antigravity-plugin/plugin.json` | Antigravity plugin manifest. |
| `README.md` | This file. |
| `skills/skill-router/SKILL.md` | Instructions the agent follows: routing, setup, validation, automatic mode. |
| `skills/skill-router/references/design.md` | The decision table, the questions, limits, and how to change them safely. |
| `skills/skill-router/scripts/skill_router.py` | Index, routing, validation, hook, settings edit. |
| `skills/skill-router/scripts/test_skill_router.py` | Offline tests. |
| `LICENSE` | Apache License 2.0. |

## Acknowledgements

The two-request design, the gate questions and their thresholds come from
TypeSafe's [Skill suggestion cookbook](https://docs.typesafe.ai/cookbooks/skill_suggestion.md).

## License

Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
The full text is in [`LICENSE`](LICENSE), and each source file carries
`SPDX-License-Identifier: Apache-2.0`.
