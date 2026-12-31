# Recipe: Yeachan-Heo/oh-my-claudecode

The local fork branch `dev-dev` is upstream `origin/dev` plus a few of the user's own commits.
`origin/main` and `origin/dev` diverge after each release: main gets release-only commits (version
bumps, generated-artifact authorizations, squashed `release/*` merges), dev gets feature work.

## Branch spec

    LOCAL=dev-dev  BASE=origin/dev  EXTRA=origin/main

`origin/HEAD` points at `origin/main`, so the default BASE is wrong for `dev-dev`, and `resolve.sh`
refuses it. Save the spec once:

```sh
bash <skill-dir>/resolve.sh --local dev-dev --base origin/dev --extra origin/main --save
```

`<skill-dir>` is the directory above `recipes/`. After any `resolve.sh` run that wrote a snapshot,
the snapshot also holds it as `SKILL_DIR`, which the commands below use.

## Conflict recipes

- **`.github/generated-artifact-authorizations.json`**: release-only commits touch it, and dev edits
  it too (main-to-dev sync PRs append entries), so expect a conflict at most EXTRA commits. On
  2026-11-12 there were 15 commits only on main, including two squashed releases (v5.8.5, v5.8.6).
  ```sh
  . "$(git rev-parse --git-path sync-upstream.env)"
  node "$SKILL_DIR/json-merge3.mjs" .github/generated-artifact-authorizations.json authorizations pullNumber,targetRef
  git add .github/generated-artifact-authorizations.json
  ```
  Some historical versions repeat a `pullNumber/targetRef` key (10 of the 501 versions on
  `origin/main` and `origin/dev` scanned on 2026-12-05). The script reports them and merges them as
  the earlier per-repository script did; on 142 historical stage triples it wrote byte-identical
  results.
- **Source files in a squashed release commit**: `superseded.sh`, as in SKILL.md.
- **Generated files: `dist/**`, `bridge/**`** (both tracked, although `.gitignore` lists them): never
  hand-merge them. At a stop take either side (`git checkout --theirs` keeps the commit being
  replayed), then rebuild once the whole sync is done (see After the sync).
- **`inventory/inventory-graph.json`**, at every stop where it conflicts, in either replay:
  ```sh
  git checkout --theirs inventory/inventory-graph.json
  npm run generate:inventory
  npm run generate:inventory:verify
  git add inventory/inventory-graph.json
  GIT_EDITOR=true git rebase --continue
  ```

## After the sync

Bundles taken from either side at a stop were built from the old source. Run `pnpm build`; when it
changes tracked files under `dist/` or `bridge/`, ask whether to fold them into `dev-dev`'s own
rebuild commit (its newest commit has been "dist: rebuild dist and bridge so they match the dev-dev
source") or to add a new commit. `dist/` and `bridge/` were deleted by the v5.8.6 release PR and
restored by `c50900c95` the same day (2026-11-11); a build is also needed whenever a replayed commit
deletes them.

## Extra checks

- The final authorizations JSON contains every entry of `origin/main` and of `origin/dev`.
- `git diff "$BASE_SHA" "$NEW_BASE"` shows only main's own delta: version bumps, CHANGELOG, the JSON,
  rebuilt or removed generated files.
- `npm run generate:inventory:verify` passes.

## Report

This checkout is a local fork: do not report upstream CI gates (generated-artifact
re-authorization, owner-signed release heads) as pending work after the rewrite. The user's own fork
remote is `zchee`; nothing is pushed there unless asked.
