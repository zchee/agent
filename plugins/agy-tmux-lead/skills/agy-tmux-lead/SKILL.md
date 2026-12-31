---
name: agy-tmux-lead
description: Lead another coding agent (agy, the Antigravity CLI) that runs in a tmux pane - hand it units with a brief and a ledger, watch it without interrupting (with the Monitor tool when it is available), check its claims against primary sources, and send advice or rulings with tmux send-keys. Use when the owner says agy is implementing in a tmux pane and asks Claude to watch, advise or manage it, or to hand planned work to agy.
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
- Every message also names the superpowers skill
  (https://github.com/obra/superpowers) that agy must use for that piece of
  work (the owner's rule since 2026-12-27). The slash command says how agy
  splits the work; the skill says which procedure it follows. Sending without
  a named skill is not your call either. Pick by the kind of message:

  | The message | Skill to name |
  |---|---|
  | A new unit or a brief | `test-driven-development`; `verification-before-completion` before the freeze line |
  | A finding sent back, a ruling on a review comment | `receiving-code-review` |
  | A failing or unstable test, a result that does not fit | `systematic-debugging` |
  | A go to land | `verification-before-completion`, then `finishing-a-development-branch` |
  | A design or a plan to write | `brainstorming`, then `writing-plans` |
  | A question about state | `verification-before-completion` |

  Read a skill before you name it, because agy carries out its steps as
  written. `verification-before-completion` wants the full check run fresh;
  `finishing-a-development-branch` first runs the project's whole test suite,
  then asks which of three options to take, then cleans up the worktree;
  `brainstorming` asks its questions one at a time and waits. Put the answers
  into the same message: which reads or checks count as the verification,
  whether a local whole-suite run is wanted, which option is chosen, what
  must not be removed. Without them agy stops on a question or starts a long
  local run. A skill adds a procedure and replaces nothing: the independent
  read, CI, the go bound to a head and the owner's decisions stay as they
  are. The first time, check in agy's reply that it loaded the skill by that
  name.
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
   `/swarm Lead (advisor). ruling: read <BRIEF> completely and carry it out from "Read first". Use the superpowers skill test-driven-development for the unit and verification-before-completion before the freeze line: <which checks count, which runs are not wanted>.`
2. The brief holds, in this order: the goal and done conditions that can be
   checked (pull request open, CI on the landing commit, replies posted, ledger
   line written); what to read first; the ledger rule (one line per claim,
   stop and completion, time from `date`); the units with their current state
   and what is unread or unverified; boundaries (what agy must never touch);
   rules that exist nowhere else in the repository; the superpowers skills
   agy must use, with the answers to what they ask.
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

agy does not call you. You learn of a frozen pull request, a question or a
finished unit only by looking, so keep a watch running for as long as agy has
work in flight, and start it before you begin long work of your own. On
2026-12-26 a lead reported "waiting for agy to freeze the pull request" with
no watch running; agy waited 42 minutes for a read until the owner noticed.

### With the Monitor tool (preferred)

Monitor turns every stdout line of a script into a notification and keeps the
script running, so one start covers many events. A one-shot background
command ends at its first event and has to be started again after each one,
and that restart is the step that gets forgotten.

Write the script to a file in your scratch directory once, then start it:
`Monitor(command: "bash <file>", description: "agy: ledger, main and pull requests, pane", timeout_ms: 1800000)`.

```bash
#!/usr/bin/env bash
# One stdout line per event about agy; silent while nothing changes.
# What was last seen is kept in STATE, so a start after a gap reports what
# changed while no watch was running.
set -u
REPO='<repository root>'; LEDGER='<LEDGER>'; PANE='<PANE>'
STATE='<a file in your scratch directory, one per ledger>'
QUIET_AFTER=90; MAX_CATCHUP=12

count() { wc -l < "$LEDGER" 2>/dev/null | tr -d ' '; }
hosted() { # main and the open pull requests with their heads
  local m p
  m="$(git -C "$REPO" ls-remote origin refs/heads/main 2>/dev/null | cut -c1-8)"
  p="$(cd "$REPO" && gh pr list --json number,headRefOid --jq '[.[] | "\(.number):\(.headRefOid[0:8])"] | sort | join(",")' 2>/dev/null | tail -n 1)"
  [ -n "$m" ] && printf 'main=%s open=[%s]' "$m" "$p"
}
pane_sum() { tmux capture-pane -p -t "$PANE" -S -40 2>/dev/null | cksum | cut -d' ' -f1; }
pane_facts() { # facts about the pane, never its text
  local t inp dialog
  t="$(tmux capture-pane -p -t "$PANE" -S -12 2>/dev/null | sed 's/[[:space:]]*$//')"
  inp="$(printf '%s\n' "$t" | grep -E '^>' | tail -n 1)"
  dialog="$(printf '%s\n' "$t" | grep -cE '^Settings$|Keyboard: ')"
  if [ "$inp" = ">" ]; then inp=empty; elif [ -n "$inp" ]; then inp="has text (${#inp} chars)"; else inp="not shown"; fi
  printf 'input line %s, settings-screen lines %s' "$inp" "$dialog"
}
st_get() { [ -f "$STATE" ] && sed -n "s/^$1=//p" "$STATE" | head -n 1; }
save() { # through a temporary file, so a start never reads half a state
  printf 'ledger=%s\nlines=%s\nhosted=%s\nseen_at=%s\n' "$LEDGER" "$lines" "$h_last" "$(date +%s)" > "$STATE.tmp" 2>/dev/null \
    && mv -f "$STATE.tmp" "$STATE" 2>/dev/null
}

lines="$(count)"; lines="${lines:-0}"
h_last="$(hosted)"; s_last="$(pane_sum)"; changed="$(date +%s)"; state=busy; told=0; tick=0
# An earlier run's state counts only for the same ledger and only when its numbers are numbers.
p_lines="$(st_get lines)"; p_h="$(st_get hosted)"; p_seen="$(st_get seen_at)"; gap="no earlier state"
case "$p_lines" in ''|*[!0-9]*) p_lines="";; esac
case "$p_seen" in ''|*[!0-9]*) p_seen="";; esac
if [ "$(st_get ledger)" = "$LEDGER" ] && [ -n "$p_seen" ]; then
  gap="unwatched for $((changed - p_seen))s"
else
  p_lines=""; p_h=""
fi
echo "armed $(date '+%H:%M:%S %Z'): ledger lines=$lines ${h_last:-hosting unread}; pane: $(pane_facts); $gap"
if [ -n "$p_lines" ] && [ "$lines" -gt "$p_lines" ]; then
  missed=$((lines - p_lines)); show="$missed"
  if [ "$missed" -gt "$MAX_CATCHUP" ]; then
    echo "ledger while unwatched: $missed new lines, the last $MAX_CATCHUP follow; read the others in the file"
    show="$MAX_CATCHUP"
  fi
  tail -n "$show" "$LEDGER" | cut -c1-320 | sed 's/^/ledger (while unwatched): /'
elif [ -n "$p_lines" ] && [ "$lines" -lt "$p_lines" ]; then
  echo "ledger while unwatched: line count fell from $p_lines to $lines; the file was rewritten, read it"
fi
if [ -n "$p_h" ] && [ -n "$h_last" ] && [ "$h_last" != "$p_h" ]; then
  echo "hosting (while unwatched): $h_last (was $p_h)"
fi
[ -z "$h_last" ] && h_last="$p_h" # unreadable now: compare the next read with the earlier run's
save
while :; do
  sleep 15; tick=$((tick + 1))
  n="$(count)"; n="${n:-$lines}"
  if [ "$n" -gt "$lines" ]; then
    tail -n "$((n - lines))" "$LEDGER" | cut -c1-320 | sed 's/^/ledger: /'; lines="$n"
  elif [ "$n" -lt "$lines" ]; then
    echo "ledger $(date '+%H:%M:%S'): line count fell from $lines to $n; the file was rewritten, read it"; lines="$n"
  fi
  if [ $((tick % 2)) -eq 0 ]; then
    h="$(hosted)"
    if [ -n "$h" ] && [ "$h" != "$h_last" ]; then
      echo "hosting $(date '+%H:%M:%S'): $h (was ${h_last:-unread})"; h_last="$h"
    fi
  fi
  save
  s="$(pane_sum)"; now="$(date +%s)"
  if [ -n "$s" ] && [ "$s" != "$s_last" ]; then s_last="$s"; changed="$now"; state=busy; fi
  if [ "$state" = busy ] && [ $((now - changed)) -ge "$QUIET_AFTER" ]; then
    echo "pane $(date '+%H:%M:%S'): quiet for ${QUIET_AFTER}s; $(pane_facts)"; state=quiet
  fi
  d="$(tmux capture-pane -p -t "$PANE" -S -12 2>/dev/null | grep -cE '^Settings$|Keyboard: ')"
  if [ "${d:-0}" -gt 0 ] && [ "$told" = 0 ]; then echo "pane $(date '+%H:%M:%S'): a settings screen is open"; told=1; fi
  if [ "${d:-0}" -eq 0 ]; then told=0; fi
done
```

- The `armed` line is the proof that the watch runs. Do not report "watching
  agy" before you have seen it.
- The script rewrites `STATE` on every tick with the ledger line count and the
  hosting state it last saw. A start after a gap (an expiry answered late, a
  new session) prints what changed in between, marked `while unwatched`, and
  the `armed` line says how long nothing was watching. The pane is not
  replayed: read it yourself after a gap.
- Keep one `STATE` file per ledger in your scratch directory. Delete it when
  you want the watch to start from the present, for example after you have
  read the whole ledger yourself.
- It prints one line per event and nothing in between. Monitor stops a script
  that prints too much, and every line is a turn you spend.
- A pane event carries facts, not text: whether the input line is empty and
  whether a settings screen is open. The owner may be typing to agy, and the
  screen can hold things that do not belong in your transcript. Read the pane
  yourself after the event.
- "Quiet" means the pane stopped changing: agy finished, waits for you or the
  owner, or waits on CI. Read the pane before concluding which. The patterns
  `^>`, `Settings` and `Keyboard:` match agy's screen as of 2026-12-26; check
  them against the pane if a state you can see never produces an event.
- A Monitor lasts 30 minutes at most and sends one notice when it expires.
  Start it again on every expiry notice while agy has work in flight. The
  notice is what tells "agy is quiet" from "the watch is dead".
  A late restart loses no ledger line and no hosting change, but agy may have
  waited for you the whole time, so restart at once.
- An event cannot reach you while one of your own commands is running. Put
  long waits in the background, or you are deaf for their whole length.
- Write in the run's durable notes that the watch is a Monitor, where the
  script is, and that it is started again on expiry. The next session does not
  inherit a running watch.

### Without the Monitor tool

Start one background command that wakes you; do not poll in the foreground.
It ends at its first event, so start it again after every wake-up.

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

### Either way

- Read the state of `main` when the watch starts. A landing that happened
  before the watch started is not an event; check the branch yourself before
  starting it.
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
5. Record what you checked and what you sent. A Monitor keeps running; a
   one-shot watch has to be started again now.

Send at a milestone (a ledger line, a stopped pane). A message typed while
agy is mid-task interrupts the task.

## Sending a message

1. Capture the pane and confirm the input line is empty. If the owner or agy
   has text there, wait.
2. Compose one line: no newline inside (a newline submits early), the slash
   command first (`/swarm `, `/boost ` or `/teamwork `, chosen by the shape of
   the work), then sender and kind, then the finding with its evidence
   (`file:line`, a commit, a measured output), then the smallest correction,
   then the superpowers skill agy must use and the answers it will ask for
   (see "Authority to type into the pane"):
   `/swarm Lead (advisor). ruling: <finding and evidence>; <correction>. Use the superpowers skill <name>: <answers>.`
   Look up every reference you cite before sending; a wrong plan or issue
   number makes agy doubt the rest.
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
