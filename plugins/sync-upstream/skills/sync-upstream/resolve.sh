#!/usr/bin/env bash
# Resolve, validate and snapshot the branch spec of the sync-upstream skill:
#
#   LOCAL = BASE + (non-merge commits only on EXTRA) + (LOCAL's own commits)
#
# Each branch comes from an argument, else from git config sync-upstream.<LOCAL>.base / .extra
# (written by --save), else from a default: LOCAL is the current branch, BASE is the default branch
# of the remote named "upstream" (or "origin" when there is none), EXTRA is none.
#
# Read-only apart from two writes: the snapshot at $(git rev-parse --git-path sync-upstream.env),
# which later shell calls source because shell variables do not survive from one call to the next,
# and, with --save, the two git config keys. No snapshot is written when LOCAL is up to date.
#
# Must stay compatible with bash 3.2 (macOS /bin/bash): no mapfile, no associative arrays. Command
# output is captured into files rather than read through process substitution, so that a failing
# git command stops the script instead of yielding an empty list.

set -euo pipefail

usage() {
  cat <<'EOF'
usage: resolve.sh [<base> [<extra>]] [--local <branch>] [--base <ref>] [--extra <ref> | --no-extra]
                  [--save] [--allow-published]

  <base>, --base     upstream branch LOCAL is built on (e.g. origin/dev)
  <extra>, --extra   second upstream branch whose own commits LOCAL also carries (e.g. origin/main)
  --no-extra         ignore a saved extra branch for this run
  --local            branch to sync (default: the current branch)
  --save             store base and extra in git config sync-upstream.<local>.base / .extra
  --allow-published  skip the check that refuses to replay commits already published upstream
EOF
}

die() {
  printf 'resolve.sh: %s\n' "$*" >&2
  exit 1
}
warn() { printf 'warning: %s\n' "$*" >&2; }

local_arg='' base_arg='' extra_arg='' no_extra=0 save=0 allow_published=0 npos=0
value_of() {
  [[ -n $2 ]] || die "$1 needs a value"
  printf '%s' "$2"
}
while [[ $# -gt 0 ]]; do
  case $1 in
    --local | --base | --extra)
      [[ $# -ge 2 ]] || die "$1 needs a value"
      v=$(value_of "$1" "$2")
      case $1 in --local) local_arg=$v ;; --base) base_arg=$v ;; --extra) extra_arg=$v ;; esac
      shift 2
      ;;
    --local=* | --base=* | --extra=*)
      v=$(value_of "${1%%=*}" "${1#*=}")
      case $1 in --local=*) local_arg=$v ;; --base=*) base_arg=$v ;; --extra=*) extra_arg=$v ;; esac
      shift
      ;;
    --no-extra) no_extra=1 && shift ;;
    --save) save=1 && shift ;;
    --allow-published) allow_published=1 && shift ;;
    -h | --help)
      usage
      exit 0
      ;;
    -*)
      usage >&2
      die "unknown option: $1"
      ;;
    *)
      npos=$((npos + 1))
      case $npos in
        1)
          [[ -z $base_arg ]] || die "base given twice ('$base_arg' and '$1')"
          base_arg=$1
          ;;
        2)
          [[ -z $extra_arg ]] || die "extra given twice ('$extra_arg' and '$1')"
          extra_arg=$1
          ;;
        *) die "too many arguments at '$1' (expected at most <base> <extra>)" ;;
      esac
      shift
      ;;
  esac
done
[[ $no_extra -eq 0 || -z $extra_arg ]] || die "--no-extra conflicts with the extra branch '$extra_arg'"

SKILL_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
git rev-parse --git-dir >/dev/null 2>&1 || die "not inside a git repository"
cd "$(git rev-parse --show-toplevel)"

tmp=$(mktemp -d "${TMPDIR:-/tmp}/sync-upstream.XXXXXX")
trap 'rm -rf "$tmp"' EXIT

# --- working tree --------------------------------------------------------------------------------

for d in rebase-merge rebase-apply; do
  [[ ! -d $(git rev-parse --git-path "$d") ]] || die "a rebase is in progress; finish or abort it first"
done
if ! git diff --quiet || ! git diff --cached --quiet; then
  die "tracked files have uncommitted changes; commit or stash them first"
fi

r_alias=$(git config --get alias.r || true)
case $r_alias in
  *--gpg-sign*--committer-date-is-author-date* | *--committer-date-is-author-date*--gpg-sign*) ;;
  *) warn "git alias 'r' is '${r_alias:-unset}', not 'rebase --gpg-sign --committer-date-is-author-date'; spell the rebase out with those flags" ;;
esac

# --- branch spec -------------------------------------------------------------------------------

if [[ -n $local_arg ]]; then
  LOCAL=$local_arg src_local='argument'
else
  LOCAL=$(git symbolic-ref --quiet --short HEAD) || die "HEAD is detached; pass --local <branch>"
  src_local='current branch'
fi
git show-ref --verify --quiet "refs/heads/$LOCAL" || die "'$LOCAL' is not a local branch"

saved() { git config --get "sync-upstream.$LOCAL.$1" || true; }

if [[ -n $base_arg ]]; then
  BASE=$base_arg src_base='argument'
elif BASE=$(saved base) && [[ -n $BASE ]]; then
  src_base="git config sync-upstream.$LOCAL.base"
else
  remote=origin
  if grep -qx upstream <<<"$(git remote)"; then remote=upstream; fi
  BASE=$(git symbolic-ref --quiet --short "refs/remotes/$remote/HEAD") ||
    die "no base branch: pass <base> (refs/remotes/$remote/HEAD is unset; 'git remote set-head $remote --auto' sets it)"
  src_base="default branch of remote '$remote'"
fi

saved_extra=$(saved extra)
if [[ $no_extra -eq 1 ]]; then
  EXTRA='' src_extra='--no-extra'
  [[ -z $saved_extra ]] ||
    warn "--no-extra: commits a previous sync carried from '$saved_extra' are replayed as $LOCAL's own commits"
elif [[ -n $extra_arg ]]; then
  EXTRA=$extra_arg src_extra='argument'
elif [[ -n $saved_extra ]]; then
  EXTRA=$saved_extra src_extra="git config sync-upstream.$LOCAL.extra"
else
  EXTRA='' src_extra='none'
fi

commit_of() { git rev-parse --verify --quiet "$1^{commit}" || die "'$1' does not name a commit (fetch first?)"; }
full_name() { git rev-parse --symbolic-full-name "$1" 2>/dev/null || true; }

LOCAL_SHA=$(commit_of "refs/heads/$LOCAL")
BASE_SHA=$(commit_of "$BASE")
base_full=$(full_name "$BASE")
[[ $base_full != "refs/heads/$LOCAL" ]] || die "base '$BASE' is the branch being synced"

EXTRA_SHA='' EXTRA_FORK=''
if [[ -n $EXTRA ]]; then
  EXTRA_SHA=$(commit_of "$EXTRA")
  extra_full=$(full_name "$EXTRA")
  [[ $extra_full != "refs/heads/$LOCAL" ]] || die "extra '$EXTRA' is the branch being synced"
  [[ $EXTRA_SHA != "$BASE_SHA" || $extra_full != "$base_full" ]] || die "base and extra are the same branch"
  EXTRA_FORK=$(git merge-base "$EXTRA_SHA" "$BASE_SHA") || die "'$EXTRA' and '$BASE' share no history"
fi
LOCAL_BASE=$(git merge-base "$LOCAL_SHA" "$BASE_SHA") || die "'$LOCAL' and '$BASE' share no history"

# A previous sync placed copies of EXTRA's commits directly on LOCAL_BASE, below LOCAL's own
# commits. The copies have new hashes, and different patch-ids where a conflict was resolved, but
# `git r` keeps author email, author time and subject, so those three identify them.
key_fmt='%ae%x1f%at%x1f%s'
: >"$tmp/extra-keys"
if [[ -n $EXTRA ]]; then
  git log --no-merges --format="$key_fmt" "$LOCAL_BASE..$EXTRA_SHA" >"$tmp/extra-keys.raw"
  sort -u "$tmp/extra-keys.raw" >"$tmp/extra-keys"
fi

remote_of_ref() { # refs/remotes/<remote>/<branch> -> <remote>; the longest configured name wins
  local best='' r
  for r in $(git remote); do
    case $1 in
      refs/remotes/"$r"/*) if [[ ${#r} -gt ${#best} ]]; then best=$r; fi ;;
    esac
  done
  printf '%s' "$best"
}
base_remote=''
case $base_full in
  refs/remotes/*) base_remote=$(remote_of_ref "$base_full") ;;
  refs/heads/*) base_remote=$(remote_of_ref "$(full_name "$BASE@{upstream}")") ;;
esac

# A repository-specific recipe documents its branch spec, so it is named even in a refusal.
RECIPE=''
url=$(git remote get-url "${base_remote:-origin}" 2>/dev/null || true)
url_name=$(basename "${url%/}" .git 2>/dev/null || true)
for name in "$url_name" "$(basename "$PWD")"; do
  if [[ -n $name && -f $SKILL_DIR/recipes/$name.md ]]; then
    RECIPE=$SKILL_DIR/recipes/$name.md
    break
  fi
done
recipe_hint=${RECIPE:+
The recipe for this repository names its branch spec: $RECIPE}

# --- published-commit guard ----------------------------------------------------------------------
# Rebasing LOCAL onto the wrong upstream branch replays that branch's missing history as a linear
# series (a branch built on origin/dev rebased onto origin/main replays every dev commit since the
# release fork). Those commits are published on BASE's remote; LOCAL's own commits and the carried
# copies of EXTRA's commits are not. The remote branch named like LOCAL is normally LOCAL's own
# pushed copy, but it can also be an integration branch that shares the name (a local `dev` built
# on origin/dev), so a commit found only there still counts as published when someone other than
# the user wrote it and it is not a carried copy of an EXTRA commit.

if [[ -z $base_remote ]]; then
  msg="cannot check '$BASE' for commits already published upstream: it is neither a remote-tracking branch nor a local branch with an upstream. Pass a remote-tracking branch, or --allow-published to skip the check.$recipe_hint"
  [[ $allow_published -eq 1 ]] || die "$msg"
  warn "--allow-published: $msg"
else
  own_ref="refs/remotes/$base_remote/$LOCAL"
  git for-each-ref --format='%(refname)' "refs/remotes/$base_remote/" >"$tmp/remote-refs"
  while IFS= read -r ref; do
    case $ref in
      "refs/remotes/$base_remote/HEAD" | "$own_ref") ;;
      *) printf '^%s\n' "$ref" ;;
    esac
  done <"$tmp/remote-refs" >"$tmp/foreign-refs"
  git rev-list --no-merges --topo-order "$LOCAL_SHA" "^$BASE_SHA" >"$tmp/replay"
  git rev-list --no-merges --stdin "$LOCAL_SHA" "^$BASE_SHA" <"$tmp/foreign-refs" >"$tmp/off-foreign"
  grep -vxFf "$tmp/off-foreign" "$tmp/replay" >"$tmp/published" || true
  if git show-ref --verify --quiet "$own_ref"; then
    ident=$(git var GIT_AUTHOR_IDENT 2>/dev/null) || die "no git author identity (set user.email); it is needed to tell $LOCAL's own commits apart"
    me=$(sed -n 's/^.*<\(.*\)>.*$/\1/p' <<<"$ident")
    git rev-list --no-merges --stdin "$LOCAL_SHA" "^$BASE_SHA" "^$own_ref" <"$tmp/foreign-refs" >"$tmp/off-all"
    grep -vxFf "$tmp/off-all" "$tmp/off-foreign" >"$tmp/own-ref-only" || true
    while IFS= read -r c; do
      line=$(git log -1 --format="%ae%x1f$key_fmt" "$c")
      if [[ ${line%%$'\x1f'*} != "$me" ]] && ! grep -qxF -- "${line#*$'\x1f'}" "$tmp/extra-keys"; then
        printf '%s\n' "$c" >>"$tmp/published"
      fi
    done <"$tmp/own-ref-only"
  fi
  grep -xFf "$tmp/published" "$tmp/replay" >"$tmp/published-ordered" || true
  excess=$(wc -l <"$tmp/published-ordered" | tr -d ' ')
  if [[ $excess -gt 0 ]]; then
    newest=$(head -n 1 "$tmp/published-ordered")
    git for-each-ref --format='%(refname)' --contains "$newest" "refs/remotes/$base_remote/" >"$tmp/holders.raw"
    { grep -vx "refs/remotes/$base_remote/HEAD" "$tmp/holders.raw" || true; } | sed 's#^refs/remotes/##' >"$tmp/holders"
    holders=$(head -n 8 "$tmp/holders" | paste -sd ' ' -)
    msg="$BASE..$LOCAL would replay $excess commit(s) already published on '$base_remote', newest:
  $(git log -1 --format='%h %ae %s' "$newest")
  contained in: ${holders:-no branch of $base_remote}
If one of those is the branch $LOCAL is built on, it is the base: rerun with --base <it>, and with
--extra $BASE when $BASE's own commits must stay. A commit found only on $base_remote/$LOCAL counts
when someone else wrote it and it is not a carried copy of EXTRA: when a previous sync carried it,
pass that sync's EXTRA (or save it with --save). When the listed branches only hold $LOCAL's own
work, rerun with --allow-published.$recipe_hint"
    [[ $allow_published -eq 1 ]] || die "$msg"
    warn "--allow-published: $msg"
  fi
fi

# --- carried commits -----------------------------------------------------------------------------

LAST_CARRIED=$LOCAL_BASE
: >"$tmp/carried" && : >"$tmp/own" && : >"$tmp/stray"
git log --reverse --topo-order --no-merges --format="%H%x1f$key_fmt" "$LOCAL_BASE..$LOCAL_SHA" >"$tmp/local-commits"
in_own=0
while IFS= read -r line; do
  sha=${line%%$'\x1f'*}
  if [[ -n $EXTRA ]] && grep -qxF -- "${line#*$'\x1f'}" "$tmp/extra-keys"; then
    if [[ $in_own -eq 0 ]]; then
      LAST_CARRIED=$sha
      printf '%s\n' "$sha" >>"$tmp/carried"
    else
      printf '%s\n' "$sha" >>"$tmp/stray"
    fi
  else
    in_own=1
    printf '%s\n' "$sha" >>"$tmp/own"
  fi
done <"$tmp/local-commits"

# An EXTRA commit counts as present in LOCAL when a previous sync carried it, or when applying it
# to LOCAL changes nothing (the rebase dropped it as empty or as already applied).
EXTRA_ONLY=0 uncarried=0 merge_tree_warned=0
: >"$tmp/extra-only"
if [[ -n $EXTRA ]]; then
  git rev-list --reverse --topo-order --no-merges "$BASE_SHA..$EXTRA_SHA" >"$tmp/extra-only"
  EXTRA_ONLY=$(wc -l <"$tmp/extra-only" | tr -d ' ')
  : >"$tmp/carried-keys"
  while IFS= read -r c; do git log -1 --format="$key_fmt" "$c" >>"$tmp/carried-keys"; done <"$tmp/carried"
  local_tree=$(git rev-parse "$LOCAL_SHA^{tree}")
  while IFS= read -r c; do
    key=$(git log -1 --format="$key_fmt" "$c")
    if grep -qxF -- "$key" "$tmp/carried-keys"; then continue; fi
    rc=0
    merged=$(git merge-tree --write-tree --merge-base="$c^" "$LOCAL_SHA" "$c" 2>/dev/null) || rc=$?
    if [[ $rc -gt 1 && $merge_tree_warned -eq 0 ]]; then
      warn "git merge-tree --merge-base failed (git 2.40 or later is needed); EXTRA commits the rebase dropped as empty keep the status at 'sync needed'"
      merge_tree_warned=1
    fi
    [[ ${merged%%$'\n'*} == "$local_tree" ]] || uncarried=$((uncarried + 1))
  done <"$tmp/extra-only"
fi
behind=$(git rev-list --count "$LOCAL_SHA..$BASE_SHA")
merges=$(git rev-list --merges --count "$LOCAL_BASE..$LOCAL_SHA")
up_to_date=0
if [[ $behind -eq 0 && $uncarried -eq 0 ]]; then up_to_date=1; fi

# --- backup name, save, snapshot -----------------------------------------------------------------

day=$(date +%Y%m%d)
BACKUP="backup/$LOCAL-pre-rebase-$day"
n=2
while git show-ref --verify --quiet "refs/heads/$BACKUP"; do
  BACKUP="backup/$LOCAL-pre-rebase-$day-$n"
  n=$((n + 1))
done

if [[ $save -eq 1 ]]; then
  git config "sync-upstream.$LOCAL.base" "$BASE"
  if [[ -n $EXTRA ]]; then
    git config "sync-upstream.$LOCAL.extra" "$EXTRA"
  else
    git config --unset "sync-upstream.$LOCAL.extra" || true
  fi
fi

# With nothing to replay from EXTRA the new base is BASE itself. Otherwise NEW_BASE stays unset until
# the EXTRA replay records it, so a lost record stops the next rebase instead of dropping EXTRA.
NEW_BASE=''
if [[ $EXTRA_ONLY -eq 0 ]]; then NEW_BASE=$BASE_SHA; fi

ENV_FILE=$(git rev-parse --git-path sync-upstream.env)
case $ENV_FILE in /*) ;; *) ENV_FILE=$PWD/$ENV_FILE ;; esac
if [[ $up_to_date -eq 1 ]]; then
  rm -f "$ENV_FILE"
else
  {
    printf '# sync-upstream snapshot written by resolve.sh at %s\n' "$(date '+%Y-%m-%d %H:%M:%S %Z')"
    for v in LOCAL BASE EXTRA LOCAL_SHA BASE_SHA EXTRA_SHA LOCAL_BASE EXTRA_FORK LAST_CARRIED EXTRA_ONLY BACKUP SKILL_DIR RECIPE ENV_FILE; do
      printf '%s=%q\n' "$v" "${!v}"
    done
    if [[ -n $NEW_BASE ]]; then printf 'NEW_BASE=%q\n' "$NEW_BASE"; fi
  } >|"$ENV_FILE"
fi

# --- report --------------------------------------------------------------------------------------

short() { git rev-parse --short "$1"; }
list() { # <file of shas> <limit>
  local count
  count=$(wc -l <"$1" | tr -d ' ')
  head -n "$2" "$1" >"$tmp/list"
  while IFS= read -r c; do git log -1 --format='  %h %<(16,trunc)%ae %s' "$c"; done <"$tmp/list"
  if [[ $count -gt $2 ]]; then printf '  ... %d more\n' $((count - $2)); fi
}
paths_changed() { # <from> <to> <out>
  git diff --name-only "$1" "$2" >"$tmp/paths"
  sort -u "$tmp/paths" >"$3"
}

if [[ $up_to_date -eq 1 ]]; then
  printf 'sync-upstream spec (no snapshot written: nothing to do)\n'
else
  printf 'sync-upstream spec (snapshot: %s)\n' "$ENV_FILE"
fi
printf '  LOCAL  %-24s %s  (%s)\n' "$LOCAL" "$(short "$LOCAL_SHA")" "$src_local"
printf '  BASE   %-24s %s  (%s)\n' "$BASE" "$(short "$BASE_SHA")" "$src_base"
if [[ -n $EXTRA ]]; then
  printf '  EXTRA  %-24s %s  (%s)\n' "$EXTRA" "$(short "$EXTRA_SHA")" "$src_extra"
else
  printf '  EXTRA  (none: %s)\n' "$src_extra"
fi
printf '  LOCAL_BASE %s  LAST_CARRIED %s  backup %s\n' "$(short "$LOCAL_BASE")" "$(short "$LAST_CARRIED")" "$BACKUP"
printf '%s is %d commit(s) behind %s\n' "$LOCAL" "$behind" "$BASE"
if [[ -n $EXTRA ]]; then
  printf 'commits only on %s (non-merge, replayed onto %s): %d\n' "$EXTRA" "$BASE" "$EXTRA_ONLY"
  list "$tmp/extra-only" 20
  printf 'carried by the previous sync (dropped and re-carried): %d\n' "$(wc -l <"$tmp/carried" | tr -d ' ')"
  list "$tmp/carried" 20
fi
printf "own commits of %s (replayed last): %d\n" "$LOCAL" "$(wc -l <"$tmp/own" | tr -d ' ')"
list "$tmp/own" 40
if [[ -s $tmp/stray ]]; then
  warn "commits matching $EXTRA sit above $LOCAL's own commits; they would be replayed on top of their originals. Stop and ask before rebasing:"
  list "$tmp/stray" 20 >&2
fi
if [[ $merges -ne 0 ]]; then warn "$LOCAL has $merges merge commit(s) since $BASE; the rebase drops them"; fi
if [[ $EXTRA_ONLY -gt 0 ]]; then
  printf 'predicted conflicts replaying %s onto %s:\n' "$EXTRA" "$BASE"
  paths_changed "$EXTRA_FORK" "$BASE_SHA" "$tmp/a"
  paths_changed "$EXTRA_FORK" "$EXTRA_SHA" "$tmp/b"
  comm -12 "$tmp/a" "$tmp/b" | sed 's/^/  /'
fi
paths_changed "$LOCAL_BASE" "$BASE_SHA" "$tmp/a"
if [[ $EXTRA_ONLY -gt 0 ]]; then
  paths_changed "$EXTRA_FORK" "$EXTRA_SHA" "$tmp/b"
  sort -u "$tmp/a" "$tmp/b" >"$tmp/c"
  mv "$tmp/c" "$tmp/a"
fi
paths_changed "$LAST_CARRIED" "$LOCAL_SHA" "$tmp/b"
printf "predicted conflicts replaying %s's own commits:\n" "$LOCAL"
comm -12 "$tmp/a" "$tmp/b" | sed 's/^/  /'
if [[ -n $RECIPE ]]; then printf 'recipe: %s\n' "$RECIPE"; fi
printf 'undo after the sync: git switch %q && git reset --hard %q\n' "$LOCAL" "$BACKUP"
if [[ $up_to_date -eq 1 ]]; then
  printf 'status: up to date\n'
else
  printf 'status: sync needed\n'
fi
