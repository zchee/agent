#!/usr/bin/env bash
# At a rebase stop while EXTRA's commits replay onto BASE: for each conflicted file, find the BASE
# commit since EXTRA forked whose version of the file equals the replayed commit's version. A hit
# means BASE already holds (and has usually moved past) that content, so the file is resolved with
# `git checkout --ours`. A miss means the replayed commit carries content BASE never had. The hit's
# date is printed because a hit much older than the release can also mean the release restored an
# old version on purpose; that file needs a look instead of `--ours`.
#
# Usage: superseded.sh <base> <extra> [<replayed-commit>]   (default commit: REBASE_HEAD)

set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo 'usage: superseded.sh <base> <extra> [<replayed-commit>]' >&2
  exit 2
fi
cd "$(git rev-parse --show-toplevel)"

commit_of() {
  git rev-parse --verify --quiet "$1^{commit}" || {
    echo "superseded.sh: '$1' does not name a commit" >&2
    exit 1
  }
}
base=$(commit_of "$1")
extra=$(commit_of "$2")
src=$(commit_of "${3:-REBASE_HEAD}")
fork=$(git merge-base "$extra" "$base")

tmp=$(mktemp -d "${TMPDIR:-/tmp}/superseded.XXXXXX")
trap 'rm -rf "$tmp"' EXIT

blob_at() { git rev-parse --verify --quiet "$1:$2" 2>/dev/null || echo DELETED; }

git diff --name-only -z --diff-filter=U >"$tmp/conflicted"
n=0
while IFS= read -r -d '' f; do
  n=$((n + 1))
  want=$(blob_at "$src" "$f")
  git rev-list "$fork..$base" -- "$f" >"$tmp/revs"
  hit=''
  while IFS= read -r c; do
    if [[ $(blob_at "$c" "$f") == "$want" ]]; then
      hit=$(git log -1 --format='%h %as %s' "$c" | cut -c1-80)
      break
    fi
  done <"$tmp/revs"
  printf '%-50s %s\n' "$f" "${hit:-NOT FOUND in BASE since $(git rev-parse --short "$fork")}"
done <"$tmp/conflicted"
if [[ $n -eq 0 ]]; then echo 'no conflicted files'; fi
