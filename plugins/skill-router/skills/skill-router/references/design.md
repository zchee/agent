# How the router decides

Read this when a routing result needs explaining or when you are about to change
the questions, the thresholds, or the index.

## Contents

- Two requests
- The decision table
- Large directories: domain groups
- Limits and cost
- Changing things safely

## Two requests

The design follows TypeSafe's "Skill suggestion" cookbook
(https://docs.typesafe.ai/cookbooks/skill_suggestion.md), which measured it on a
194-skill library. State is `{"request": "<the user's words>"}` in both requests.

**Request 1, rank.** One `Choice` over every skill name, with the one-line
description as each option's criteria. Its probabilities are the ranking. The
same request carries four `Noul` questions about the request itself: three ask in
different ways whether an action is wanted rather than an explanation, and
`named` asks whether a specific tool, format or method is named.

**Request 2, verify.** The top candidates only (three, or two per group when the
directory is split), now described by their full description and the opening of
their SKILL.md. One `Choice` asks which of them is right. One `Noul` per
candidate, `fits::<name>`, asks whether that skill does the specific thing the
request asks for; its criteria spell out what a yes means (same kind of work, a
language or stack the skill supports, the deliverable asked for) and what a no
means. This is where intent, stack, required artifact and lifecycle stage are
judged, on each skill's own text.

A second request is needed because the candidates are only known after the first.

## The decision table

| Condition | Result |
|---|---|
| `action` < 0.30 and `named` < 0.50 | None: the request does not call for a skill. Request 2 is skipped. |
| no candidate has `fits` >= 0.70 | None: nothing directly matches. |
| one or more candidates have `fits` >= 0.70 | Load the one the verify `Choice` rates highest among them. Confidence = its `fits`. |
| Jev error, timeout, missing key, unknown provider | Fallback, reason reported. |

`action` is the mean of the three action nouls, with `prose_suffices` inverted.
The gate earns its place on conversational turns: a question such as "what does
git rebase --onto do?" can score a high `fits` for a skill that explains code,
and the gate stops it before that. It also saves the second request on those
turns.

The reported confidence is the `fits` probability: how likely it is that the
chosen skill does what the request asks. It is not the `confidence` field of the
Choice answer, which measures how concentrated the distribution is, and it is not
the ranking probability, which lookalike skills split between them (two TDD
skills at 0.45 each are both good matches).

The Choice and the nouls settle different things. The Choice settles *which*
skill; the nouls settle *whether* to load anything.

## Large directories: domain groups

A `Choice` takes at most 255 options and a question at most 32k tokens (64k per
request). While the directory fits, request 1 is a single request. Beyond that
the index packs whole domains (security, testing, debugging-performance,
review-refactoring, infra-cicd, architecture-data, language-runtime,
ml-data-science, docs-content, agent-workflow, general) into as few groups as
fit, request 1 becomes one request per group sent in parallel, and the two
leaders of every group go to request 2, which picks the final winner.

Domains are assigned by keyword at index time. That is deliberately cheap: every
group's leaders meet again in request 2, so a skill filed under the wrong domain
is still found. `index` prints how many ranking requests the current directory
needs.

## Limits and cost

- Both requests go to one provider, TypeSafe, OpenRouter, Gemini or Vertex
  AI, chosen once per route (`resolve_provider()`). TypeSafe and OpenRouter share the System
  One wire format, and Gemini's is translated in the client (below), so nothing
  in the questions or in `decide()` depends on the provider. OpenRouter's responses
  also carry `usage.cost`, which the result and the log report as `cost`.
- The model is also chosen once per route (`resolve_model()`). 0.70, the gate
  thresholds and the limits below describe Jev. Another vendor's decision model
  on OpenRouter returns probabilities of its own calibration and has limits of
  its own, so its numbers mean something only after `validate` has been run
  with it. A question it refuses to answer makes the route a fallback.
- Gemini's Decisions API (`gemini`, model `gemini-decision-2`) asks the same
  question types in another envelope, and `gemini_request()` and
  `gemini_response()` translate it in the client, so `decide()` and the
  questions are unchanged. The state goes in `input` as one text block holding
  its JSON. Question keys must match `[A-Za-z0-9_-]{1,64}`, so `gate::<name>`
  and `fits::<skill>` are sent as `q0`, `q1`, ... and mapped back. A noul's
  criteria become `true_description` and `false_description`. The response names
  no model and reports `usage.total_input_tokens`. Its limits are wider than
  Jev's (255 options per Choice, 1,000 questions and 262,144 tokens per request),
  so the partitioning above still fits. A Choice needs at least two options
  there, so a group or a shortlist of one skill is sent without its `which`
  Choice and counts as certain (`choice_question()`); a one-skill group past the
  first, which then has nothing to ask, sends no ranking request at all.
  `gemini-decision-1`: $0.10 per million input tokens on the paid tier.
  Validated on the same directory: `gemini-decision-1` on 2026-12-11, 9 of 10
  cases, median route 828 ms; `gemini-decision-2` on 2026-12-18, 10 of 10,
  median route 963 ms; neither made a wrong load.
- Vertex AI (`vertex`, model `gemini-decision-2`) serves the same Decisions
  API schema, so it uses the same translation. What differs is the transport:
  the endpoint carries the project (`Provider.url()`, which refuses anything that
  is not a project ID or number), and the credential is an OAuth access token,
  fetched once per route by `gcloud auth print-access-token` within the route's
  deadline and shared by the parallel ranking requests (`Provider.credential()`),
  unless `SKILL_ROUTER_VERTEX_ACCESS_TOKEN` holds one. The command runs in a
  session of its own, and the whole process group is killed when it exits or
  at the deadline, so a helper it leaves behind can neither hold the pipes open
  nor outlive the route. `SKILL_ROUTER_ENDPOINT` must be a loopback address or
  an `https` `googleapis.com` host, since the token is the account's
  `cloud-platform` credential, not a key for one service. Nothing caches it, so the
  fetch (about 0.37 s) is paid on every route. The router reads no `confidence`
  field, so the new `confidence` on `score` questions in Gemini Decision 2
  does not reach `decide()`. Its noul and choice probabilities differ from
  Gemini Decision 1's; 0.70 held on the ten validation cases on 2026-12-18
  (10 of 10, median route 1,576 ms).
- Jev 1.14: $0.042 per million input tokens at either Jev provider, output free
  (OpenRouter's listing checked 2026-12-06). A directory of 150 skills is about
  9k tokens for request 1 and 1 to 2k for request 2.
- Through OpenRouter a full route measured 0.74 to 1.0 s where TypeSafe took
  0.42 to 0.46 s (2026-12-06, six and five routes).
- Typical latency is 0.1 to 0.3 s per request, and request 2 reuses request 1's
  connection. The whole route is cut off at `SKILL_ROUTER_TIMEOUT_MS` (by
  default 2000 ms, or 4000 ms on Vertex AI, whose first route after an idle
  spell measured 2.7 s); a failed request is not retried, so a slow or failing
  API costs at most that deadline and then the normal selection runs.
- Token counts are estimated as UTF-8 bytes / 3, on the safe side of the limit.

## Changing things safely

- Prefer better state over cleverer wording: a missing skill, a vague one-liner,
  or a description that hides what the skill produces explains most misses.
- Keep one judgment per question. If a new consideration matters (for example a
  hard language mismatch), add a separate noul and combine it in `decide()`
  rather than lengthening an existing question.
- Compare wordings by sending both variants as separate questions in one request
  over the same state, on requests that were not used to write them.
- Do not fit the thresholds to the ten validation cases. 0.70 is the load
  threshold the user asked for; the gate thresholds are the cookbook's.
- `scripts/test_skill_router.py` covers the index, the decision table, the hook and
  the settings edit offline:
  `uv run --with pytest pytest -q scripts/test_skill_router.py`.
