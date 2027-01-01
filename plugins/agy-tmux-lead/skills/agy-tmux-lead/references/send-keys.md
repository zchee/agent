# Leading agy by hand: the pane-only procedure

`agy_lead.py` does everything below when it can: `watch` replaces both watch
scripts, and `send --pane` types the message under the same conditions. Use
this page when the helper itself cannot run (no `python3`; without `lsof` it
sends nothing for a bound ledger), or to understand what the helper does when
it reports `transport: send-keys`.

The pane is all you have here. agy's screen is an alternate screen without
scrollback, so a capture shows the visible rows only.

## Before typing anything

Type only when all of these hold. The helper checks the same things and
refuses otherwise.

- The pane's current command is `agy` (`tmux display-message -p -t "$PANE" '#{pane_current_command}'`).
  If agy exited, the text and Enter go to a shell.
- The input box is at the bottom and empty: a row that is `>` alone, or `>`
  followed by a dim hint, between two rule rows, with nothing but the status
  bar under it. A draft too long for one row continues on indented rows
  inside the same box; a box with such rows is not empty.
- No dialog is open. A question and the trust prompt replace the input box;
  the settings screen opens below a box that has lost the focus. In both
  cases Enter answers or searches.
- The pane still shows the conversation you are leading. After `/clear`,
  `/fork` or `/resume` it shows another one. The helper checks this through
  the conversation's lock; by hand, read the screen.
- The message is one line. A newline submits early.
- You are not trying to interrupt a running turn. Typed text is queued until
  the turn ends; it cannot stop agy.

## Sending a message by hand

1. Capture the pane and confirm the input line is empty. If the owner or agy
   has text there, wait.
2. Compose one line: no newline inside (a newline submits early), the slash
   command first (`/swarm `, `/boost ` or `/teamwork `, chosen by the shape of
   the work), then sender and kind, then the finding with its evidence
   (`file:line`, a commit, a measured output), then the smallest correction:
   `/swarm Lead (advisor). ruling: <finding and evidence>; <correction>.`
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

## Watching with the Monitor tool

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

## Watching without the Monitor tool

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
