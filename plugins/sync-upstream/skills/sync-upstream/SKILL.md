---
name: sync-upstream
description: Rebase a local fork branch onto its upstream branch, optionally also carrying the commits that exist only on a second upstream branch (such as a release-only main), without linearizing upstream history. Use when asked to sync, update or rebase a local fork branch onto upstream, or to rebase a branch "onto origin/main and origin/dev".
argument-hint: "[<base> [<extra>]] [--local <branch>] [--base <ref>] [--extra <ref> | --no-extra] [--save] [--allow-published]"
---

# Sync a local branch onto its upstream branches

The end state, for three branches resolved per run:

    LOCAL = BASE + (non-merge commits only on EXTRA) + (LOCAL's own commits)

- **LOCAL**: the local branch that is rewritten (default: the current branch).
- **BASE**: the upstream branch LOCAL is built on, such as `origin/dev`.
- **EXTRA** (optional): a second upstream branch whose own commits LOCAL also carries, such as an
  `origin/main` that gets release-only commits after each release. Without EXTRA the sync replays
  LOCAL's own commits onto BASE and nothing else.

Arguments for this run: `$ARGUMENTS` (when unexpanded, take them from the user's request after any
leading slash command).

Pass them to `resolve.sh`. Positional arguments are `<base> [<extra>]`; flags pass through as written.
Prose such as "rebase dev-dev onto origin/main, then origin/dev" names the two upstream branches in
no fixed role: BASE is the one LOCAL is built on, and the other is EXTRA. `resolve.sh` refuses a
BASE whose replay would carry commits already published upstream, which is what a swapped pair
does, so a wrong guess fails before anything is rewritten. With no branches given, the saved spec
in `git config sync-upstream.<LOCAL>.base` / `.extra` applies, else the default branch of the remote
named `upstream` (or `origin`).

## Do not

- **Do not rebase LOCAL directly onto EXTRA** (`git rebase origin/main` on a branch built on
  `origin/dev`). EXTRA lacks BASE's history since they forked, so git replays every non-merge BASE
  commit since then as a linear series and conflicts wherever BASE and LOCAL touched the same files
  (63 commits in oh-my-claudecode on 2026-10-06; the user aborted it twice).
- Do not `git cherry-pick` (it restamps committer dates); use the `git r` alias
  (`rebase --gpg-sign --committer-date-is-author-date`).
- Do not drop `--no-update-refs` from the rebases below. With `rebase.updateRefs=true` a rebase also
  moves every branch that points into the replayed range: a local branch given as EXTRA (such as
  `main`) and the backup branch, which is the undo path.
- Do not touch the local copies of BASE or EXTRA, and do not push, unless asked.
- Run the repository's tests only if asked ("テストはいらない" means skip them, and say so).

## Inputs

`<skill-dir>` below is the directory containing this `SKILL.md`; the snapshot `resolve.sh` writes
records it as `SKILL_DIR` for later shell calls.

```sh
git fetch --all --prune
bash "<skill-dir>/resolve.sh" <arguments>
```

`resolve.sh` never rewrites a commit or a branch. It refuses, with exit 1, when tracked files are
dirty, a rebase is in progress, a ref does not resolve, BASE cannot be checked against a remote, or
the replay range `BASE..LOCAL` holds commits already published on BASE's remote. That last check
catches a wrong or swapped BASE and names the remote branches holding those commits. When one of
them is an upstream integration branch, it is the real BASE (and the requested one is probably
EXTRA). When they are only LOCAL's own pushed topic branches, rerun with `--allow-published`.

On success it prints where each branch came from, the commits only on EXTRA, the commits a previous
sync carried, LOCAL's own commits, predicted conflicts, a free backup branch name and the undo
command, plus a `recipe:` line when the repository has one. Unless LOCAL is up to date it writes
all of this to a snapshot that every later shell call sources, because shell variables do not
survive from one call to the next:

```sh
. "$(git rev-parse --git-path sync-upstream.env)"
```

- `status: up to date`: report that and stop; no snapshot was written.
- A `recipe:` line: read that file now. It holds the repository's own conflict recipes and checks.
- A warning about commits matching EXTRA above LOCAL's own commits: stop and ask before rebasing.
- Branches given explicitly that this branch always uses: rerun once with `--save`, so later runs
  need no arguments.

Rerunning `resolve.sh` rewrites the snapshot from the current branches; after any rerun, restart at
step 1.

## Steps

1. **Back up**:
   ```sh
   . "$(git rev-parse --git-path sync-upstream.env)"
   git branch "$BACKUP" "$LOCAL_SHA"
   ```
2. **Put EXTRA's delta on top of BASE.** Skip this step when `EXTRA_ONLY` is 0; the snapshot then
   already holds `NEW_BASE`.
   ```sh
   . "$(git rev-parse --git-path sync-upstream.env)"
   git r --no-update-refs "$BASE_SHA" "$EXTRA_SHA"
   ```
   This replays exactly the commits `resolve.sh` listed as only on EXTRA, skips any whose change
   BASE already has, and leaves a detached HEAD; git's warning about leaving commits behind is
   expected. Resolve each stop by kind, then `git add` and `GIT_EDITOR=true git rebase --continue`:
   - **A JSON file holding an array of entries that both branches append to** (an authorization or
     changelog registry): do not trust rerere or a textual union, which once kept an entry the
     release commit had deleted. After sourcing the snapshot, run
     `node "$SKILL_DIR/json-merge3.mjs" <path> <array-field> <key-field>[,<key-field>...]`.
   - **Source files in a squashed release commit**: a release branch is a snapshot of BASE, so BASE
     has usually moved past it. After sourcing the snapshot,
     `bash "$SKILL_DIR/superseded.sh" "$BASE_SHA" "$EXTRA_SHA"` lists, per conflicted file,
     the BASE commit (with its date) whose version equals the release's; resolve every file it finds
     with `git checkout --ours`. A file it does not find carries release-only content, and a hit far
     older than the release may be a deliberate restore: resolve those on their merits.
   - **Generated files** (bundles, generated indexes): never hand-merge them. Take one side or
     regenerate them, as the recipe says.

   When the rebase has finished, record the new base:
   ```sh
   E="$(git rev-parse --git-path sync-upstream.env)" && . "$E"
   if [ -d "$(git rev-parse --git-path rebase-merge)" ] || git symbolic-ref -q HEAD >/dev/null ||
     ! git merge-base --is-ancestor "$BASE_SHA" HEAD; then
     echo "the EXTRA replay has not finished on a detached HEAD above BASE; NEW_BASE not recorded"; exit 1
   fi
   printf 'NEW_BASE=%s\n' "$(git rev-parse HEAD)" >> "$E"
   ```
3. **Replay LOCAL's own commits onto the new base**:
   ```sh
   . "$(git rev-parse --git-path sync-upstream.env)"
   : "${NEW_BASE:?NEW_BASE is not recorded; restart at step 1}"
   git switch "$LOCAL"
   [ "$(git rev-parse HEAD)" = "$LOCAL_SHA" ] || { echo "$LOCAL moved since resolve.sh; rerun it"; exit 1; }
   git r --no-update-refs --onto "$NEW_BASE" "$LAST_CARRIED"
   ```
   `LAST_CARRIED` is the newest commit a previous sync carried from EXTRA, found by author email,
   author time and subject, which `git r` keeps even when a conflict was resolved; with none it is
   `LOCAL_BASE`. Naming it is required: once a conflict was resolved in a carried commit its patch-id
   differs, so the rebase would not drop the old copy on its own. Check the carried list
   `resolve.sh` printed (authored upstream, directly below LOCAL's own commits) before running this.
   Conflicts here: generated files per the recipe; anything else on its merits; if the intent is
   unclear, stop and ask (`git rebase --abort` restores LOCAL).

## Success criteria

```sh
. "$(git rev-parse --git-path sync-upstream.env)"
git log --reverse --format='%h %G? a=%ai c=%ci %s' "$BASE_SHA..$LOCAL"
git rev-list --count "$LOCAL..$BASE_SHA"
[ -z "$EXTRA_SHA" ] || git cherry "$LOCAL" "$EXTRA_SHA"
```

- The log lists, oldest first, the commits only on EXTRA and then LOCAL's own commits. Name in the
  report any commit the rebase dropped as already applied or empty.
- Every line shows `G` and author date equal to committer date. EXTRA's commits by other authors are
  now signed with the user's key; that is expected.
- The count is `0`.
- `git cherry` prints `-` for every EXTRA commit that replayed without a conflict. A `+` is expected
  only for a commit whose conflicts were resolved; for those, check content instead:
  `git diff "$BASE_SHA" "$NEW_BASE"` shows only EXTRA's own delta.
- The recipe's checks pass, and `git status` is clean.

Then delete the snapshot so a later run cannot source stale SHAs:
`rm "$(git rev-parse --git-path sync-upstream.env)"`.

## Report

State the resolved LOCAL, BASE and EXTRA and where each came from (argument, saved config,
default), the backup branch name, every conflict and how it was resolved, that tests were not run
(if so), and that nothing was pushed. Mention local copies of BASE or EXTRA that are behind their
remotes. Give the undo command exactly as `resolve.sh` printed it (`undo after the sync: ...`).
