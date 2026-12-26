# Rules for a Fable lead

These rules apply only when the session's configured model, as the environment
block states it, is a Fable model. `~/.claude/CLAUDE.md` points here.

## Security-gated work: keep the lead(orchestrator) off the credential path

When you are the lead running on a Fable model, and a step involves handling a
live credential — reading a stored auth token, adding a Bearer token to an
outbound request, or probing an authenticated endpoint — running that step
**myself** can trigger a dual-use security check whose fallback path lands on
an Opus model. That fallback is expensive and usually unwanted.

Keep the credential out of the lead context by one of two routes:

1. **Delegate to an executor worker off Fable** — for iterative probing,
   multi-step auth work, and unattended runs. Spawn
   `oh-my-claudecode:executor` with the Agent tool and a distinct `name`,
   without a `model` override, so the worker runs on the executor's configured model
   (`agents.executor.model` in `~/.config/claude-omc/config.jsonc`) instead of
   the Fable path whose check falls back to an Opus model. That configured
   model must not be a Fable model, and this worker never gets
   `model: "fable"`. The worker holds the token and
   performs the network/auth work; the lead receives only the derived facts
   (observed wire fields, a verdict, a decision) and never reads the raw
   secret.
2. **User runs it** (`! <cmd>`) — when a single manual call suffices and the
   user is at the terminal. The credential never passes through any agent;
   the lead parses only the raw output. Poor fit for iterative probing, and
   unavailable in an unattended run.

When delegation shifts ownership away from what a frozen execution contract
assigns, record it as a numbered deviation in that contract's ledger.

## Security reviews on a Fable lead: delegate to a team worker (GPT Daybreak Blue, else opus)

Security-review work — anything framed as a 'security review', 'security
findings', vulnerability hunting, or triaging/remediating such findings —
must not run in a Fable lead context: those workloads can trip
the dual-use security check whose fallback lands on an Opus model (expensive,
unwanted). Instead, spawn a **worker with the Agent tool, on GPT Daybreak Blue
(`claude-gpt-6.1-sol-daybreak[1m]`, agent type `gpt61-sol-daybreak-security-reviewer`, see the
cross-vendor section of `~/.claude/CLAUDE.md`; opus when the gateway or the
routing is unavailable)**, and delegate the security-review execution there. The Fable lead receives the findings
report and rules on it; it never performs the review itself. This is a
global rule for all projects.

## Detect a Fable → Opus fallback yourself, then flag the switch-back point

**Detection is the assistant's job, not the user's.** Do not wait to be told
a fallback happened. The reliable signal is self-identity: the model
generating a turn knows which model it is, and the session's configured model
is stated in the environment block. When those disagree — the environment
names a Fable model and the turn is being served by an Opus model — a fallback has fired.
Check that at the start of any turn following dual-use-adjacent material
(security findings, vulnerability triage, credential handling, exploit
mechanics). Secondary signals, less reliable and to be treated as hints
rather than proof: a harness notice or system reminder naming a model change,
and an unexplained shift in cost or latency. Content alone is only a
*prediction* that a fallback is likely, never a detection — do not report a
fallback on that basis; say the material is fallback-prone instead.

**On detecting one, say so in that same turn** — name that the turn is being
served by the fallback model, and name the material that most likely tripped
it — rather than continuing silently. Then start tracking the switch-back
point, and **volunteer it; never wait to be asked.** Announce it the moment
all three hold:

1. the triggering work is finished (the blocking finding closed, the
   credential-path step done),
2. its commit is gated, committed and pushed, with nothing of that work left
   in the tree, and
3. the current turn is the **last** one relaying the triggering material —
   so the switch-back point is the turn *after* the final report.

Flag that point with a visible marker rather than burying it in a summary,
and name any pending follow-up that would re-arm the trigger (a security
re-review of the fix, another credential-touching step), saying whether it is
optional, so the user can decide before switching rather than after.

Background for the advice given when asked: the safeguard's fallback is a
**content-level, per-request** classification of what the current turn is
processing — not context length and not session state. So `/compact` does not
clear it (the summary keeps the subject matter that trips it) and `/new` only
"works" by discarding the content, which returns the moment the work resumes.
The real lever is routing: keep the lead off the triggering material and
delegate it, per the two sections above.
