#!/usr/bin/env bash
set -eo pipefail

# From 2.1.339 the CLI is built with `bun build --compile --aot`: bin/claude.exe carries native
# code and no JavaScript source, so there is no cli.js to carve and nothing for webcrack. Those
# releases go through bun-aot-decompiler instead, installed from the claude branch's worktree with
#   cargo +nightly install --locked --path /Users/zchee/src/github.com/zchee/bun-aot-decompiler.claude/crates/cli
# (+nightly because $RUSTFLAGS carries -Z options).
AOT_DECOMPILER="${AOT_DECOMPILER:-bun-aot-decompiler}"

command -v "${AOT_DECOMPILER}" >/dev/null || {
  echo "FATAL: ${AOT_DECOMPILER} not found; install it with the cargo command at the top of $0" >&2
  exit 1
}

mv ./.agents ./BETAS.md ./ENV.md ../

VER_TIMESTAMP=$(cat ../claude-code-reverse-hack/scripts/claude-code.timestamp.txt)
for vt in ${VER_TIMESTAMP}; do
  if [[ "$vt" == "#"* ]]; then
    break
  fi

  version="$(echo -n "${vt}" | cut -d'|' -f 1)"

  fd --max-depth=1 --exclude='.git' --exclude='.omx' --exclude='.omc' --exclude='CLAUDE.md' --exclude='.gitattributes' --exclude='.gitignore' --exclude='hack' --exclude='init.bash' --exec rm -rf {}
  mkdir tmp
  tar xf "../claude-code-reverse-hack/tarballs/claude-code-${version}.tgz" -C ./tmp
  mv -f $(find ./tmp/package -mindepth 1 -maxdepth 1) ./
  rm -rf ./tmp

  jq 'del(.scripts.prepare)' package.json | sponge package.json
  npm i

  # Number of BUNAOT01 images: a plain `bun build --compile` binary reports 0. Do not grep for
  # the magic instead: the same 8 bytes also occur as an immediate inside Bun's own code.
  # A failed inspect stops the import rather than falling through to the JS path: the decompiler
  # reads AOT formats 5 (2.1.339-2.1.346) and 6 (2.1.347-2.1.353) and refuses any other version.
  aot_images="$("${AOT_DECOMPILER}" inspect --json ./bin/claude.exe | jq '.images | length')" || break
  if ((aot_images > 0)); then
    # Committed: the env / anthropic-beta / settings-schema surface, the AOT counterpart of
    # cli.unpack.js for the rederive-env-schema skill. elapsed_ms is dropped so that the file
    # is byte-identical across runs; the relative path keeps `executable` stable too.
    "${AOT_DECOMPILER}" extract ./bin/claude.exe --env --betas --schema --json | jq 'del(.elapsed_ms)' >aot-extract.json || break
    # Committed: the same report for diffing between releases. function_index and function_name
    # are renumbered every build, like minified identifiers, so they are removed and the
    # remaining records deduplicated and sorted (2.1.339 -> 2.1.340: 86,405 diff lines -> 3,354).
    # Keep aot-extract.json too: its function_index locates a record in this tag's decompile.
    jq 'walk(if type == "object" then del(.function_index, .function_name) else . end)
      | .env.records |= unique
      | .betas.records |= unique
      | .schema.schema_builders |= unique
      | .schema.properties |= unique' aot-extract.json >aot-extract.noindex.json || break
    mkdir -p "./hack/aot/${version}"
    # Committed: the image metadata (format version, Bun revision, function counts), and every
    # string literal left in the binary, the closest thing to cli.unpack.js for `rg`. The raw
    # string dump carries file offsets that move every build, so it stays under hack/, and the
    # committed list keeps only the text: one JSON-escaped string per line (a multi-line string
    # stays on one line), sorted and deduplicated.
    "${AOT_DECOMPILER}" inspect --json ./bin/claude.exe --emit-stored-strings-jsonl "./hack/aot/${version}/stored-strings.jsonl" >aot-inspect.json || break
    jq -r 'select(.type == "string") | .text | tojson' "./hack/aot/${version}/stored-strings.jsonl" | LC_ALL=C sort -u >aot-strings.jsonl || break
    # Not committed: the pseudo-JS listing is about 3.3 GB per release, so it stays in the
    # git-excluded hack/ tree. decompile writes over its output directory without clearing it,
    # so clear it first or chunks from an earlier run survive.
    rm -rf "./hack/aot/${version}/decompiled"
    "${AOT_DECOMPILER}" decompile ./bin/claude.exe --out "./hack/aot/${version}/decompiled" || break
  else
    claude --effort=xhigh --model=claude-sonnet-5-5 --dangerously-skip-permissions --verbose --include-partial-messages --output-format stream-json -p "/extract-cli-from-claude-exe"
    NODE_OPTIONS='--max-old-space-size=20480' webcrack --no-jsx cli.js >cli.unpack.js || break
  fi

  rm -rf cli.js node_modules package-lock.json

  git add .
  GIT_COMMITTER_DATE=$(echo -n "${vt}" | cut -d'|' -f 2) git commit -m "${version}"
  git tag --force -a "${version}" -m "${version}"
done

mv ../.agents ../BETAS.md ../ENV.md ./
