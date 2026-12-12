---
name: claude-code-marketplace-to-openai
description: Generate a Codex .agents/plugins/marketplace.json from a Claude Code .claude-plugin/marketplace.json, mapping source shapes and lowercase categories onto Codex's title-case taxonomy.
when_to_use: Use when a plugin repository must publish the same plugins to the other agent's marketplace, or after its source manifest changed.
---

# Claude Code marketplace → Codex marketplace

The inverse of [[openai-marketplace-to-claude-code]]. A Codex entry carries only
`name`, `source`, `policy`, a title-case `category`, and an optional
`interface.displayName`; per-plugin prose lives in each plugin's own manifest.
The conversion therefore **drops** `description`, `author`, `homepage`,
`version`, `strict`, `skills`, `lspServers`, `tags`/`keywords`, and the
top-level `renames` map — Codex reads none of them.

## Run

```bash
~/.claude/skills/claude-code-marketplace-to-openai/generate.py --repo <repo>
```

It is a `uv run --script` file: run it directly, not through `python3`.
`--codex <path>` points at a clone of `openai/plugins` (default
`~/src/github.com/openai/plugins`), whose two manifests supply Codex's own
category for plugins that exist in both ecosystems. `--name` and
`--display-name` set the header on a first run; later runs keep what the output
file already carries.

## What the conversion decides

**Field order follows `api_marketplace.json`**: `name`, `source`, `policy`,
`category`, `interface`. Entry order is the Claude file's order, unchanged.

**Sources translate, they do not degrade.** Codex accepts `url` and
`git-subdir` with `url`/`path`/`ref`/`sha` exactly as Claude spells them; only
Claude's bare relative path becomes `{"source": "local", "path": …}`.

**Categories: Codex's own assignment wins** where a plugin exists in both
marketplaces (`supabase`→Developer Tools, `posthog`→Data & Analytics,
`slack`→Communication). Otherwise `NAME_OVERRIDES` then `CATEGORY_MAP` in
`generate.py`. An unmapped slug, or a missing category with no override, stops
the run rather than defaulting.

**Policy is uniform** — `AVAILABLE` / `ON_INSTALL`. `products: ["CODEX"]` in
openai/plugins marks OpenAI's own distribution and is not copied.

## Verify

```bash
export CODEX_HOME=$(mktemp -d)
codex plugin marketplace add <repo>
codex plugin list                       # every entry parses and resolves
codex plugin add <local-plugin>@<marketplace-name>
codex plugin add <git-subdir-plugin>@<marketplace-name>
```

Codex auto-discovers `skills/`, `commands/`, and `agents/` at the plugin root,
so a Claude Code plugin with no `.codex-plugin/plugin.json` still installs and
resolves its components. `codex` has no `validate` subcommand — `plugin list`
against a throwaway `CODEX_HOME` is the parse check.
