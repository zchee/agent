---
name: agy-tmux-lead
description: Lead another coding agent (agy, the Antigravity CLI) that runs in a tmux pane - hand it units with a brief and a ledger, watch it without interrupting (with the Monitor tool when it is available), check its claims against primary sources, and send advice or rulings through agy's local server, or with tmux send-keys when that path is not usable. Use when the owner says agy is implementing in a tmux pane and asks Claude to watch, advise or manage it, or to hand planned work to agy.
triggers:
  - agy
  - antigravity
  - tmux send-keys
  - agy を監視
  - agy にアドバイス
  - agy に委譲
  - watch agy
  - monitor agy
  - agy を monitor
  - lead agy
---

# Lead agy through a tmux pane

You (Claude) are the lead. agy is a separate agent with its own model, its own
session and no view of yours. The channels between you are files in the
repository, agy's conversation on its local server, and the pane agy runs in.

`$LEAD` below means `python3 <this skill's directory>/scripts/agy_lead.py`. It
is the only way you talk to agy's server: it reads agy's state, sends your
messages, and types into the pane instead when the server path cannot be
used. Never call agy's server yourself and never read its daemon file;
`references/rpc.md` says what the helper checks and why.

## Inputs

- `PANE`: the tmux target of agy's pane, as the owner names it (for example
  `hack:0`). Check it with `tmux list-panes -a` before the first read.
- `BRIEF`: the brief file agy was started from, in the repository.
- `LEDGER`: the file agy appends one line to per milestone. Every `$LEAD`
  command takes `--ledger "$LEDGER"`; that is what selects agy's conversation.
- `CONVERSATION`: the id of agy's conversation. agy writes it to the ledger
  (see "Handing work to agy"), or the owner gives it.
- The owner's ruling on your role (see "Role"). Ask once if it was not given.

## Authority to send to agy

- Sending text to another agent needs the owner's say-so, whichever way it
  travels. Without it, write the advice in your report and let the owner send
  it.
- Every message opens with one of agy's multi-agent slash commands (the
  owner's rule since 2026-12-26; before that the prefix was optional):
  `boost` for one hard, narrow problem, `swarm` for broad work that splits
  cleanly into independent pieces, `teamwork` for long, multi-milestone work
  (it first runs a scoping interview and works in its own project directory,
  so it rarely fits a change inside one repository). Which of the three to
  use is your call; sending without one is not, and `$LEAD send` requires
  `--slash`. This holds for every message: a brief, a send-back, a go, an
  answer. Do not hold back because of agy's quota.
- Every message starts with its sender's role, `Lead (advisor).` (the owner's
  format since 2026-12-25). `$LEAD send` writes it; you never write it
  yourself and never remove it. A message sent through the server is recorded
  as a user message, exactly like the owner's own input, so the label is the
  only thing that keeps your text apart from the owner's. Never write as the
  owner, and mark the owner's own words as relayed. If agy asks who the lead
  is, answer truthfully.
- A message is either a `ruling` or `advice, not a ruling` (`--kind ruling`
  or `--kind advice`). agy treats a ruling as decided and an advice as
  something to weigh.

## Role

Record which one applies, with the time from `date`, where the run keeps its
decisions. It changes what you do on every wake-up.

| Role | You do | You do not |
|---|---|---|
| Lead that gates | Hand over units, read diffs before landing, land | Edit trees agy claimed |
| Advisor only | Check what landed, send gaps | Implement, land, gate, give pace or style direction |

Under either role, a gap worth sending is one of: a control that fails open, a
failure reported as success, a statement (comment, document, pull-request
text) that a concrete input makes false. Everything else is a suggestion and
may go to the pull request's follow-ups without holding agy.

## Handing work to agy

1. Write the brief as a file in the repository; start agy with a one-line
   prompt that points at it:
   `cd <repo> && agy --add-dir <extra worktree dir> -i 'Read <BRIEF> completely, then carry it out from "Read first". Reply to me in <language>.'`
   Start agy from an interactive shell, not through a compound command, and
   not with `--no-server`: a standalone agy can only be reached by typing.
2. The brief holds, in this order: the goal and done conditions that can be
   checked (pull request open, CI on the landing commit, replies posted, ledger
   line written); what to read first; the ledger rule (one line per claim,
   stop and completion, time from `date`); the units with their current state
   and what is unread or unverified; boundaries (what agy must never touch);
   rules that exist nowhere else in the repository.
3. Make the first task of the brief "append your conversation id to the
   ledger", with the command to run:
   `echo "conversation: ${ANTIGRAVITY_ROOT_CONVERSATION_ID:-$ANTIGRAVITY_CONVERSATION_ID}" >> <LEDGER>`
   The root id comes first because a subagent's shell carries the subagent's
   own id in the second variable.
4. Make the last done condition "write the final report to the owner in the
   pane". Without it agy can end a run on a sentence that only announces the
   report.
5. Say who lands. If agy lands, write the landing conditions; if you land,
   say that "ready to land" is agy's last state.
6. Before you say a tree is ready to hand over, wait for your own last check
   on it to finish. "Handing over" is a point where a check must be complete,
   exactly as a push is.
7. If the brief changes after agy may have read it, tell agy which section to
   read again.

When the id is in the ledger, bind it:

```bash
$LEAD bind --ledger "$LEDGER" --conversation "$CONVERSATION" --pane "$PANE"
```

`bind` refuses unless the pane runs agy in one of the conversation's
workspaces and shows that conversation's newest user message together with
agy's reply to it, so bind after agy has answered and before the reply
scrolls away. A refusal is not an obstacle to work
around: read the reason. If agy is already running and has not written its
id, ask for it with one message typed into the pane
(`$LEAD send ... --pane "$PANE"` on an unbound ledger types it).

Calibrate strictness to what slows agy down: repeated whole-suite local runs,
a mutation for every rule, a ledger line per step. Keep boundaries, signed
commits and the "independent read: done or not done" line; let CI carry the
repeated full runs.

## Watching without interrupting

agy does not call you. You learn of a frozen pull request, a question or a
finished unit only by looking, so keep a watch running for as long as agy has
work in flight, and start it before you begin long work of your own. On
2026-12-26 a lead reported "waiting for agy to freeze the pull request" with
no watch running; agy waited 42 minutes for a read until the owner noticed.

Start it with the Monitor tool, which turns every stdout line into a
notification and keeps the command running:

`Monitor(command: "$LEAD watch --ledger <LEDGER> --repo <repository root> --pane <PANE>", description: "agy: state, ledger, main and pull requests, pane", timeout_ms: 1800000)`

Without the Monitor tool, run the same command with `--once` in the
background. It exits at its first event, so start it again after every
wake-up.

The first line starts with `armed` and states what the watch sees; it is the
proof that the watch runs. Do not report "watching agy" before you have seen
it. After that the watch prints one line per event and nothing in between:

| Line | Meaning |
|---|---|
| `ledger: <text>` | agy appended a ledger line. A fallen line count means the file was rewritten: read it. |
| `hosting <time>: main=... open=[...] (was ...)` | `main` or an open pull request's head moved. |
| `agy <time>: running` / `idle (steps A -> B)` | agy's run state, once it lasted a few seconds. |
| `agy <time>: ran briefly (steps A -> B)` | A turn came and went between two looks; a turn that failed at once looks like this. |
| `agy <time>: waiting for an answer (<kind>)` | agy asks something. The kind is named, the question is not: read it with `tail` or on the pane. |
| `lead message <time>: processed` | agy took a message of yours that was queued behind a turn. |
| `lead message <time>: still queued although agy is idle` | Your message waits and nothing is running. agy delivers a queue after a failed turn only with the next user message: tell the owner. |
| `binding <time>: lost (<reason>)` | The pane shows a user message the bound conversation does not have, runs another process, sits in another directory or is gone, or a fork made a twin of the conversation. A send stops with exit 5 while this holds. `binding <time>: matches again` follows if the pane shows the bound conversation again; if it does not, `bind` again. |
| `stream <time>: failed (<code>); agy's state is read from the list` | The state stream broke. The watch still reads agy's state every few seconds and reopens the stream; nothing to do. |
| `transport <time>: rpc lost (<reason>); watching the pane only` | The server path is gone; ledger, hosting and pane events continue. `rpc again` follows when it is back. With the reason `no process holds the conversation's lock` the pane left the conversation (`/clear`, `/fork`, `/resume`, agy exited): a send stops with exit 5 until you `bind` again. |
| `pane <time>: gone` | tmux no longer has the pane. Tell the owner. |
| `pane <time>: quiet for Ns; input box <state>` | The pane stopped changing. agy finished, waits for you or the owner, waits on CI, or shows a prompt the server does not report. Read the pane. |

- An event carries facts, never conversation text. The owner may be talking
  to agy, and the conversation can hold things that do not belong in your
  transcript. Read what you need with `tail` after the event.
- `transport pane (...)` in the `armed` line means the watch has no server
  path: the ledger is unbound, agy runs standalone, or its build is not
  confirmed. Then `quiet` is your only sign that agy stopped.
- The watch keeps what it last saw per ledger. A start after a gap (an expiry
  answered late, a new session) prints what changed in between, marked
  `while unwatched`, and the `armed` line says how long nothing was watching.
- A Monitor lasts 30 minutes at most and sends one notice when it expires.
  Start it again on every expiry notice while agy has work in flight. The
  notice is what tells "agy is quiet" from "the watch is dead". A late
  restart loses no ledger line and no hosting change, but agy may have waited
  for you the whole time, so restart at once.
- An event cannot reach you while one of your own commands is running. Put
  long waits in the background, or you are deaf for their whole length.
- Write in the run's durable notes that the watch is a Monitor, the command
  it runs, and that it is started again on expiry. The next session does not
  inherit a running watch.
- Read the state of `main` when the watch starts. A landing that happened
  before the watch started is not an event.
- Never print another process's command line or environment (`ps -o command`,
  `/proc/*/environ`): detached jobs can carry secrets there.

## On each wake-up

1. Read what changed:

   ```bash
   $LEAD status --ledger "$LEDGER"           # transport, run state, steps, waiting, lead messages
   $LEAD tail --ledger "$LEDGER" --max 12     # the newest steps, one line each
   ```

   `status` counts your messages that wait behind a turn (`queued lead
   messages`) apart from those whose delivery is not known yet (`unconfirmed
   lead messages`); read `tail` before you send anything again while the
   second count is not 0.
   `tail` marks each user message `(lead)` or `(owner)`. When `status` says
   `transport: send-keys (...)`, `tail` cannot read the conversation: read the
   pane instead (`tmux capture-pane -p -t "$PANE"`; it shows the visible rows
   only, the pane has no scrollback). Also read the new ledger lines and the
   remote branch.
2. Treat the ledger, the conversation and the pane as claims. Check each one
   you will rely on against a primary source:
   - "landed": the remote branch's commit, the pull request's state and
     `mergedAt`.
   - "CI green": the check runs of that exact commit, with completion times
     before the merge time. One commit can carry two runs (pull request and
     branch push); separate them by time, not by count.
   - "fixed": the code at the fetched commit, not the description of the fix.
   - "independent read done": which model read it. agy's own verifier is on
     the author's side and does not count.
   - "real run passed": the output file, and whether it ran the commit that
     landed.
3. Check whether agy already has the point. It reads the plan and review
   comments on its own; repeating them costs it a turn.
4. Decide: nothing to send (the usual case), one message, or a report to the
   owner because the decision is theirs.
5. Record what you checked and what you sent. A Monitor keeps running; a
   `--once` watch has to be started again now.

## Sending a message

Write the body to a file: the finding with its evidence (`file:line`, a
commit, a measured output), then the smallest correction. Look up every
reference you cite before sending; a wrong plan or issue number makes agy
doubt the rest. Do not write the slash command or the label into the body.

```bash
$LEAD send --ledger "$LEDGER" --kind ruling --slash boost --text-file <file> --pane "$PANE"
```

- **It takes several seconds.** Each send checks who holds the conversation's
  lock, and that check is slow on a busy machine. Do not run two sends at once.
- **When agy takes it.** By default agy takes the message after the turn it
  is running, so you do not have to wait for a milestone before sending, and
  the turn is not interrupted. `--when next` puts the message in front of
  agy at its next step; use it only for a ruling that stops work in a wrong
  direction.
- **The body may have several lines** when it goes through the server. A body
  that has to be typed into the pane must be one line, and short: a line of
  more than about 1,000 characters can be left in the input box without
  Enter (exit 4).
- **`--pane "$PANE"`** allows the helper to type the message into the pane
  when the server certainly took nothing. Leave it out and the command stops
  with exit 3 instead. Typing happens only while the pane runs the bound agy,
  the bound conversation's lock is held (what that does and does not prove is
  in `references/rpc.md`), the input box is empty with no dialog open, and
  never for `--when next`.

What the command says, and what you do next:

| Output or exit code | Meaning | Next |
|---|---|---|
| `accepted step=N` | agy has the message as step N. | Nothing. |
| `accepted queued` | The server holds it until the running turn ends. | Nothing; the watch reports `processed`. |
| `transport: send-keys (<reason>)` then `typed` | The server path was not usable; the message was typed and shows on the pane. | Note the reason. |
| exit 3, `not sent: ...` | Nothing reached agy. | Read the reason; fix it or report to the owner. |
| exit 4, `delivery unknown` or `typed, but ...` | It may or may not have arrived. | **Do not send it again.** Read `tail` and the pane, then decide. |
| exit 5 | The pane does not show the bound conversation or has left it (`/clear`, `/fork`, `/resume`), or the ledger is not bound. Nothing was sent or typed. | Tell the owner that the pane left the bound conversation, and ask which conversation to lead now and for its id. Do not type into the pane to ask agy: it shows a conversation nobody bound, and `send` refuses for that reason. Then `bind` again; if it refuses, report to the owner. |
| exit 1 | The helper itself failed (`internal error (...)`). | For a send, treat it as exit 4. |

The same text is refused while an earlier send of it is queued or
unconfirmed. A correction of your own earlier message is a second short
message, not a silent hope that agy will not look it up.

## After agy updates

The server path is used only with agy builds the helper was checked against.
After an update, `status` says the build is not confirmed and everything
goes through the pane. `$LEAD selftest --yes` checks the new build with two
throwaway agy sessions and a few model calls; ask the owner before running
it, and read `references/rpc.md` first.

## Patterns to look for

- **Announced, not delivered.** agy's turn ends with "I will now report ..."
  after updating its own plan file. No report follows. Ask for the report and
  say what it must contain (per unit: pull request, landed commit and time,
  what was checked and how, what was not).
- **"Ready to land" then more commits.** The ledger line predates the fix.
  Ask for a correcting ledger line; do not edit agy's ledger yourself.
- **A helper that relies on `set -e`, called on the left of `||` or in `if`.**
  The call form hides every failure inside it. The fix belongs in the helper
  (check each step), because the next caller will do the same.
- **A check that proves the happy path only.** Ask for one failing direction
  in the real run and one mutation in the fail-open direction.
- **A review bot's "optional" comment.** Read it as a claim to verify, not as
  a severity. Verify a "blocking" one the same way before agy spends a fix on
  it.

## Boundaries that do not move

- Do not edit, commit in, or push from a worktree or branch agy has claimed in
  the ledger. If you find a defect there, send it.
- Do not relay an owner's approval that the owner did not give. A decision
  that is the owner's (enabling something on a host, a merge only they name,
  spending) goes into your report, not to agy as if decided.
- Do not answer agy's questions or permission prompts, and do not cancel its
  runs. Both are the owner's. The helper has no command for either; do not
  look for another way.
- Do not reach agy's server except through `$LEAD`, and do not bind a
  conversation agy or the owner did not name.
- When your context is close to its limit, write the role, the messages sent
  and the next checks to the run's durable notes before the next watch.

## Done

- Every unit in the brief has a ledger line saying landed, done or stopped
  with the reason, and each "landed" was confirmed on the hosting service.
- agy's final report to the owner is on the pane.
- Your own report lists what you verified yourself, what rests on agy's word,
  and what waits for the owner.

## References

- `references/rpc.md`: what the helper checks before it uses the server, how
  a conversation is bound, what a send does, `selftest`, and the files it
  writes.
- `references/send-keys.md`: the pane-only procedure, for when the helper
  cannot run at all.
