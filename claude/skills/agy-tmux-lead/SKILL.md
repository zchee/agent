---
name: agy-tmux-lead
description: Lead another coding agent (agy, the Antigravity CLI) that runs in a tmux pane - hand it units with a brief and a ledger, watch it without interrupting, check its claims against primary sources, and send advice or rulings with tmux send-keys. Use when the owner says agy is implementing in a tmux pane and asks Claude to watch, advise or manage it, or to hand planned work to agy.
triggers:
  - agy
  - antigravity
  - tmux send-keys
  - agy を監視
  - agy にアドバイス
  - agy に委譲
  - watch agy
  - lead agy
---

# Lead agy through a tmux pane

You (Claude) are the lead. agy is a separate agent with its own model, its own
session and no view of yours. The only channels between you are files in the
repository, the pane's screen, and keystrokes you type into the pane.

## Inputs

- `PANE`: the tmux target of agy's pane, as the owner names it (for example
  `hack:0`). Check it with `tmux list-panes -a` before the first read.
- `BRIEF`: the brief file agy was started from, in the repository.
- `LEDGER`: the file agy appends one line to per milestone.
- The owner's ruling on your role (see "Role"). Ask once if it was not given.

## Authority to type into the pane

- Typing into another agent's terminal needs the owner's say-so. Without it,
  write the advice in your report and let the owner type it.
- Every message opens with one of agy's multi-agent slash commands (the
  owner's rule since 2026-12-26; before that the prefix was optional):
  `/swarm ` for broad work that splits cleanly into independent pieces,
  `/boost ` for one hard, narrow problem, `/teamwork ` for long,
  multi-milestone work (it first runs a scoping interview and works in its own
  project directory, so it rarely fits a change inside one repository). Which
  of the three to use is your call; sending without one is not. This holds for
  every message you type into the pane: a brief, a send-back, a go, an answer.
  The owner named the third command `/teammate`; agy 1.6.4 has no command of
  that name (checked in the installed binary on 2026-12-26), and `/teamwork`
  is the one its documentation lists beside the other two. Do not hold back
  because of agy's quota.
- After the slash command, every message starts with its sender's role:
  `Lead (advisor).` (the owner's
  format since 2026-12-25; before that `Lead (Claude, advisor)`). The label
  keeps the lead's text apart from the owner's: never send unlabelled text,
  never write as the owner, and mark the owner's own words as relayed. If agy
  asks who the lead is, answer truthfully. Shortening a label is fine; sending
  with no sender, or under someone else's name, is not: put the advice in your
  report instead.
- A message is either `advice, not a ruling` or `ruling`. Say which in its
  first words. agy treats a ruling as decided and an advice as something to
  weigh; unlabelled text gets treated as an order.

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
   When agy is already running, hand the brief over as a message in the pane
   instead; like every message it opens with the slash command (see
   "Sending a message"):
   `/swarm Lead (advisor). ruling: read <BRIEF> completely and carry it out from "Read first".`
2. The brief holds, in this order: the goal and done conditions that can be
   checked (pull request open, CI on the landing commit, replies posted, ledger
   line written); what to read first; the ledger rule (one line per claim,
   stop and completion, time from `date`); the units with their current state
   and what is unread or unverified; boundaries (what agy must never touch);
   rules that exist nowhere else in the repository.
3. Make the last done condition "write the final report to the owner in the
   pane". Without it agy can end a run on a sentence that only announces the
   report.
4. Say who lands. If agy lands, write the landing conditions; if you land,
   say that "ready to land" is agy's last state.
5. Before you say a tree is ready to hand over, wait for your own last check
   on it to finish. "Handing over" is a point where a check must be complete,
   exactly as a push is.
6. If the brief changes after agy may have read it, tell agy which section to
   read again.

Calibrate strictness to what slows agy down: repeated whole-suite local runs,
a mutation for every rule, a ledger line per step. Keep boundaries, signed
commits and the "independent read: done or not done" line; let CI carry the
repeated full runs.

## Watching without interrupting

Start one background command that wakes you; do not poll in the foreground.

```bash
L='<LEDGER>'; PANE='<PANE>'; n0="$(wc -l < "$L")"
m0="$(git ls-remote origin refs/heads/main | cut -c1-8)"; start="$(date +%s)"; same=0; prev=""
while :; do
  sleep 60
  n="$(wc -l < "$L")"; m="$(git ls-remote origin refs/heads/main | cut -c1-8)"
  cur="$(tmux capture-pane -p -t "$PANE" -S -25 | cksum)"
  [ "$cur" = "$prev" ] && same=$((same+1)) || same=0; prev="$cur"
  [ "$n" -gt "$n0" ] && { echo "WAKE ledger $n0 -> $n"; break; }
  [ -n "$m" ] && [ "$m" != "$m0" ] && { echo "WAKE main $m0 -> $m"; break; }
  [ "$same" -ge 5 ] && { echo "WAKE pane unchanged 5 min"; break; }
  [ $(( $(date +%s) - start )) -ge 1500 ] && { echo "WAKE 25 min"; break; }
done
date '+%Y-%m-%d %H:%M:%S %Z'; tail -n +"$((n0+1))" "$L" | cut -c1-340
tmux capture-pane -p -t "$PANE" -S -20 | sed 's/[[:space:]]*$//' | grep -v '^$' | tail -8 | cut -c1-190
```

- Read `m0` when the watch starts. A landing that happened before the watch
  started is not a wake-up; check the branch yourself before starting it.
- An unchanged pane is often a CI wait. Read the pane before concluding that
  agy is stuck.
- Read state from files, `git`, the hosting service and the pane. Never print
  another process's command line or environment (`ps -o command`, `/proc/*/environ`):
  detached jobs can carry secrets there.

## On each wake-up

1. Read what changed: the new ledger lines, the pane tail, the remote branch.
2. Treat the ledger and the pane as claims. Check each one you will rely on
   against a primary source:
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
5. Record what you checked and what you sent, then start the watch again.

Send at a milestone (a ledger line, a stopped pane). A message typed while
agy is mid-task interrupts the task.

## Sending a message

1. Capture the pane and confirm the input line is empty. If the owner or agy
   has text there, wait.
2. Compose one line: no newline inside (a newline submits early), the slash
   command first (`/swarm `, `/boost ` or `/teamwork `, chosen by the shape of
   the work), then sender and kind
   (`/swarm Lead (advisor). ruling: ...`), then the finding with its evidence (`file:line`, a commit, a
   measured output), then the smallest correction. Look up every reference
   you cite before sending; a wrong plan or issue number makes agy doubt the
   rest.
3. Type it literally, then submit, then confirm:

```bash
tmux send-keys -t "$PANE" -l "$MSG"; sleep 1; tmux send-keys -t "$PANE" Enter
sleep 5; tmux capture-pane -p -t "$PANE" -S -14 | sed 's/[[:space:]]*$//' | grep -v '^$' | tail -7
```

4. Accepted means the input line is empty again and the message or agy's work
   on it shows above the prompt. If the text still sits in the input line,
   send `Enter` once more; do not retype.
5. A correction of your own earlier message is a second short message, not a
   silent hope that agy will not look it up.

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
  spending) goes into your report, not into the pane as if decided.
- When your context is close to its limit, write the role, the messages sent
  and the next checks to the run's durable notes before the next watch.

## Done

- Every unit in the brief has a ledger line saying landed, done or stopped
  with the reason, and each "landed" was confirmed on the hosting service.
- agy's final report to the owner is on the pane.
- Your own report lists what you verified yourself, what rests on agy's word,
  and what waits for the owner.
