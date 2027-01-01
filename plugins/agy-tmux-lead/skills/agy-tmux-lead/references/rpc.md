# What `agy_lead.py` does over agy's local server

Read this when a command reports something you did not expect, before running
`selftest`, or before changing the helper. You do not need it to use the
helper.

## The path

agy's TUI attaches to a shared local server. The helper talks Connect JSON to
that server on `127.0.0.1`, with the token from the server's daemon file
(`~/.gemini/antigravity-cli/daemon/cli-server.json`). This RPC is private to
agy: nothing documents it and a release can change it. The owner accepted that
on 2027-01-01. The helper therefore uses it only when every check below
passes. When one fails it sends nothing, or, with `--pane` and only while the
conditions for typing hold, types the message into the pane.

Never call the server yourself (no `curl`, no script of your own) and never
read the daemon file. A call outside the helper skips the checks, and the
token would end up in a command line or in your transcript.

## Calls the helper can make

All in `exa.language_server_pb.LanguageServerService`. No command takes a
method name.

| Call | Used for | What is sent |
|---|---|---|
| `GetAllCascadeTrajectories` | run state, step count, waiting steps, workspaces of every top-level conversation | `excludeSubtrajectories: true` |
| `GetCascadeTrajectorySteps` | the bound conversation's steps | `cascadeId`, `stepOffset` |
| `GetSlashCommands` | agy's own definition of `/boost`, `/swarm`, `/teamwork` | `cascadeId`, `workspaceUris` |
| `SendUserCascadeMessage` | one lead message | `cascadeId`, `items`, `deliveryStrategy`, `clientMessageId` |
| `StreamAgentStateUpdates` | `watch`: the moment run state or the queue changes. `send`, `status`: the first message only, for the server's queue of pending messages | `conversationId`, `subscriberId` |

`selftest` deletes the conversations it created with `agy conversations clean
--yes <id>`, so no call creates or deletes a conversation.

## Checks before any call for a conversation

In this order. The first one that fails ends the RPC attempt.

1. The daemon file is a regular file, owned by you, readable by nobody else.
2. The server's pid is alive and is the process listening on its port (`lsof`).
3. The server's `version` and `binaryId` are a confirmed build (see below).
4. The conversation's presence lock
   (`~/.gemini/antigravity-cli/presence/<id>.lock`) is held by the server
   process and by nothing else (`lsof`). No `lsof`, a failed `lsof`, no holder
   or several holders all fail the check.
5. The server lists the conversation.

Check 4 is the one that matters most. A TUI started with `agy --no-server`
holds its conversation's lock itself. The shared server answers a call for
such a conversation with success, loads a second copy and runs it; the TUI
shows nothing. The server even keeps listing a conversation that was created
on it and reopened standalone later, so check 5 alone does not stop this. A
conversation no TUI has open has no lock holder and is refused too: a message
to it would run where nobody looks.

## Binding a ledger to a conversation

A send is addressed by conversation id. A wrong id puts the lead's text into
another of the owner's conversations as a user message, so the id is never
guessed from a pane.

- agy writes its own id to the ledger (the brief asks for it), or the owner
  gives it. `bind` then checks the pane against that conversation.
- Every command takes `--ledger` and uses that ledger's binding only.
- Every `send` repeats the check. `/resume`, `/clear` and `/fork` in the pane
  make a binding stale.

The pane has no scrollback, so the check cannot rely on the last user message
being visible:

- A message is compared by what it says after its slash command and the
  `Lead (advisor). <kind>:` label. Both are the same for every lead message.
- The newest visible user message decides when there is one. It must be the
  conversation's newest user message: the row has to be the beginning of it,
  and a row shorter than 16 letters or digits has to be all of it. A long row
  that is something else means the pane shows another conversation
  (`mismatch`); a short one decides nothing.
- A visible row that opens with a slash command (`/word`, alone or with
  arguments), does not carry the lead's label and is not that message decides
  nothing. agy shows commands it handles itself (`/settings`, `/model ...`)
  like user messages, but they never become steps. A row with the lead's
  label (`/boost Lead (advisor). ...`) and a path such as `/tmp/notes.md ...`
  are user messages like any other.
- With no such row on screen, a line of one of agy's three newest replies (at
  least 24 letters or digits) must be visible. Command lines do not count: two
  conversations in one repository run the same commands. A Markdown link in a
  reply is compared by its text; the TUI does not show its target.
- `bind` is stricter: it wants the newest user message and a line of agy's
  reply to it, because two conversations can start from the same prompt. Bind
  after agy has answered, while both are on screen.
- Nothing recognisable is `undecidable`. `bind` and `send` refuse on mismatch
  and on undecidable alike (exit 5). `watch` prints `binding: lost` for a
  mismatch, for a pane that is gone, runs another process or sits in another
  directory, and for a fork twin, never for undecidable; `binding: matches
  again` follows when the pane shows the conversation again.
- A bind keeps the pane's tmux id and agy's process id. A pane that runs
  another process, or sits in another directory, is not the bound agy, for
  RPC and for typing alike.
- Typing also needs the bound conversation's lock to be held, by the shared
  server or by a process that runs under the pane. agy lets go of the lock
  the moment its TUI leaves the conversation, while the pane's process and
  directory stay the same; with no holder, or a holder that cannot be read,
  nothing is typed.
- A second conversation in the same workspace with the same
  `lastUserInputTime` means a fork just happened; the helper refuses until
  the two differ. Only summaries are compared; no other conversation's steps
  are read.

Known limit: a long write-in answer to one of agy's questions is drawn like a
user message but is not one, so it reads as a mismatch until a newer message
appears.

## What a send does

- The message is `Lead (advisor). ruling: ...` or
  `Lead (advisor). advice, not a ruling: ...`, after a slash-command item
  built from agy's own definition. A slash command sent as plain text is not
  expanded on this path.
- `--when idle` (default) sends `MESSAGE_DELIVERY_STRATEGY_WHEN_IDLE`: agy
  takes the message after the running turn. `--when next` sends
  `..._NEXT_INVOCATION`: agy takes it at its next model call.
- The helper sets a `clientMessageId` and confirms by it:
  - `accepted step=N`: a user-input step carries the id.
  - `accepted queued`: the id is in the server's pending queue. A queued
    message is not a step and is not in the list summary; it shows only in
    the first message of the state stream. `watch` reports
    `lead message: processed` later, or `still queued although agy is idle`.
  - exit 4: neither within a few seconds. Do not resend.
- Only a refused connection and the Connect codes `unauthenticated`,
  `permission_denied`, `not_found`, `invalid_argument` and `unimplemented`
  count as "nothing was sent". Connect attaches an error body to 5xx answers
  too, so a timeout, `internal`, `unknown`, `unavailable`,
  `deadline_exceeded` or an unreadable answer is exit 4, never a reason to
  type the message.
- The send is written to the binding before the request goes out, and the
  same text is refused while an earlier send of it is queued, unconfirmed, or
  was typed without showing on the pane.
- The presence lock is checked a second time right before the send.
- A body with control characters is refused: typed into a terminal they are
  key presses.

## Confirmed builds and `selftest`

RPC is used only with builds the helper was checked against:

| agy | binaryId | Checked |
|---|---|---|
| 1.6.7 | `7ee7bf391f463b66` | 2027-01-01, by hand, macOS arm64 |

Builds confirmed later are kept in
`${XDG_STATE_HOME:-~/.local/state}/agy-lead/confirmed-builds.json`.

agy updates every few days. After an update `status` says
`transport: send-keys (agy X (build Y) is not confirmed for RPC)`. To confirm
the new build, ask the owner first, then run:

```bash
python3 <this skill's directory>/scripts/agy_lead.py selftest --yes
```

It spends a handful of model calls on `gemini-helium-low` (`--model` changes
that) and takes a few minutes. It starts two throwaway TUIs on a tmux server
of its own, in `agy-lead/selftest-workspace` under the state directory, and
answers the trust prompt for that directory the first time, which adds it to
agy's `trustedWorkspaces`. It records the build only when all of these hold:

- the attached conversation's lock is held by the server alone;
- the pane match finds that conversation on the TUI;
- a message sent while agy is idle is processed, and it and agy's reply show
  on the TUI (the reply is a word the message does not contain);
- a message sent during a turn is queued, then processed;
- the standalone conversation is not listed by the server and holds its own
  lock. That conversation is only looked at.

It always ends both sessions and deletes the conversations it created. When a
check fails, the build stays unconfirmed and the helper keeps typing into the
pane; report which check failed to the owner.

## Files the helper writes

Under `${XDG_STATE_HOME:-~/.local/state}/agy-lead/` (`AGY_LEAD_HOME` moves
it), all readable by you only:

| File | Content |
|---|---|
| `bindings/<hash>.json` | one ledger's conversation, pane, and sends not yet confirmed |
| `watch/<hash>.json` | ledger line count, hosting state and step count last seen |
| `sends.jsonl` | one line per RPC send, and for a typed send one line before typing (`typed-unconfirmed`) and one more when the pane shows it (`typed`): time, transport, conversation, kind, a hash of the text, result. Never the text |
| `confirmed-builds.json` | builds `selftest` confirmed |

`AGY_LEAD_AGY_HOME` points the helper at another agy data directory; the
tests use it.

## Facts behind the design (agy 1.6.7, measured 2027-01-01)

- A send to an idle conversation attached to the shared server starts a turn;
  the message and the reply show on the TUI. Text in the input line stays.
- A request without a `cascadeConfig` runs with the model chosen in the TUI;
  the helper never sends a model or a config.
- While a command runs in the background, the summary says `IDLE` with
  `notFullyIdle: true`. The helper calls that running.
- The server's pending queue also holds background-task notices with their
  text. The helper counts its own messages only and prints none.
- `disableRehydration` on a step read returns tool steps untyped. It does not
  keep the server from loading a conversation, so it is not used.
- The input box is a `>` row between two rule rows. A hint in it is dim
  (SGR 90). A draft too long for one row wraps at a word and continues on
  rows indented by two spaces inside the box; a 301-character line over
  three rows was typed, entered and confirmed. The settings screen opens
  below the box and leaves it visible.
- `lsof` looks at every process to find who has a file open. On a busy
  machine that took four seconds per call, so a send takes about ten seconds,
  and the watch repeats the lock check once a minute, or at once when the
  server changed or a call failed. The kernel can say instantly that the lock
  is held (`F_GETLK`) but not by whom, because agy takes it with `flock`.
- `/clear` and `/fork` in the pane make the server release the old
  conversation's lock at once, so RPC stops with "no process holds the
  conversation's lock". The helper then refuses with exit 5, with or without
  `--pane`: the pane shows a conversation nobody bound. `/resume <other id>`
  was not measured; the same rule applies if it releases the lock too.
- The pane match cannot tell two conversations apart whose newest user
  message is the same short text (`continue`), nor two whose replies share
  the one line `bind` looks for. Either matters only while the bound
  conversation is open in a second TUI as well, because otherwise its lock is
  released and nothing is sent. Typing has the same limit: the lock says that
  some TUI has the bound conversation open, not that the pane does. With the
  conversation open in a second TUI, the pane on another one and RPC not
  usable, the message is typed into the pane's conversation.
- The pane is read again after the lock lookup, and the text is typed a few
  milliseconds later. An owner who runs `/clear` exactly then gets the text
  in the new conversation.
- Enter is pressed when the box holds the typed line, or a visible part of it
  of at least 16 letters or digits. An owner who edits that line within the
  second before Enter submits the edited line.
- The input box is recognised with up to 24 rows. A longer draft (about 2,000
  characters in an 80-column pane), or one taller than the pane, is typed but
  not entered: exit 4, with the text left in the box.
- How agy draws a line typed during a running turn, before it becomes a
  step, was not measured (a message queued over RPC does not show). If it
  shows as a `>` row, the next send takes it for a foreign message and stops
  with exit 5.
- After `/fork` and `/resume <old id>`, the copy and the original have the same
  `lastUserInputTime`; the helper refuses until a new message makes them
  differ.
- The server records a slash message with the command in front of the text
  (`/boost Lead (advisor). ...`), for a message typed in the TUI and for one
  the helper sent alike; both carry the same structured slash item.
- `/swarm` and `/teamwork` sent by the helper were taken and answered. With a
  one-line request agy answered directly; whether several agents start was not
  observed.
- Esc on an idle pane opens agy's transcript view, which takes every key. The
  helper sees no input box there and does not type.
- tmux reports a pane's command as the shell when agy was started through a
  compound shell command, and as `agy` when started from an interactive shell
  or directly.
