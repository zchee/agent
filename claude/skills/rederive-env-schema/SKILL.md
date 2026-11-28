---
name: rederive-env-schema
description: Re-derive the environment-variable catalog (ENV.md), the anthropic-beta catalog (BETAS.md), the ~/.claude.json schema and the settings.json schema from cli.unpack.js at the current tag. Use after importing a new @anthropic-ai/claude-code release, when asked to regenerate any of the four, or to diff any of those surfaces between versions.
---

# Re-derive ENV.md, claude-code.schema.json, claude-code.settings.schema.json and BETAS.md

Per-release work. Minified identifiers are regenerated every build, so a text diff between tags is noise (2.1.220→2.1.221 was ~972k changed lines): re-derive the surface at each tag and diff the **derived results**. All four artifacts are git-excluded local files — never commit them. `init.bash` moves `.agents`, `BETAS.md` and `ENV.md` aside during a release import so they survive the tree wipe; a new top-level artifact needs adding to both of its `mv` lines. The script runs under `set -eo pipefail`, so an import that aborts before the second `mv` leaves them in `../`: move them back before step 1.

## Ground rules

- The bundle is ~64 MB at 2.1.282. Do **one** tokenizing pass — `collections.Counter(re.findall(r'[A-Za-z_$][A-Za-z0-9_$]*', src))` — then look counts up. Per-name regex scans (hundreds of names × two tags) exceed tool timeouts.
- Shell calls issued in one REPL script run concurrently: `git show <prev>:cli.unpack.js > prev.js` and any reader of that file must be awaited in separate steps, or the reader sees a truncated file (this once produced a bogus 164-vs-524 count).
- Symbols are reused across tags with different meanings (`Ne` was the accessor at 2.1.221 and the builder at 2.1.224; `Y6h` was `DATABASE_URL`, then `CLAUDE_CODE_USE_NATIVE_FILE_SEARCH`). Never carry a symbol, count or line number forward, and never support a cross-release claim by counting symbol occurrences — compare names.
- Minified-identifier regexes: `$` is a legal identifier char — match `[\w$]+` with `(?<![\w.$])` boundaries (a bare `(\w+)` capture once produced a phantom 806-vs-753 gap). Builder arguments span lines (`int({\n min: …})`) — balance parens forward, never bound with `[^;]{0,N}`. Sixteen typed names are not SCREAMING_SNAKE_CASE (`CI`, `ComSpec`, `http_proxy`, `google_cloud_project`, …) — accept `[A-Za-z_][A-Za-z0-9_]*` in export-map patterns or 14 symbols stay unmapped every tag.
- **The `(?<![\w.$])` boundary is for *symbols*, never for variable or config *key* names.** Its `.` excludes exactly the dot-preceded reads that dominate both surfaces — `<accessor>.NAME` and `<getter>().KEY`. Applied to env names at 2.1.232 it hid the accessor read of every migrated variable and made 8 live knobs look dead. For a name, count whole-token occurrences with no dot exclusion.
- Occurrence counts prove *presence*, not liveness, and zero does not prove absence. A name can be read only through a template-computed key (`` pef(`OTEL_EXPORTER_OTLP_${e}_COMPRESSION`) ``) and so have **zero** literal occurrences while the knob has worked for releases; when a later tag spells it out in a registry, the naive reading is "new variable" and the truth is "newly named". Conversely a name with 2–3 occurrences may be export-map + registry entries and have no reader at all.
- Bundled SDKs are re-emitted in the `(0, ns.getStringFromEnv)("NAME")` call form. A regex anchored on `getStringFromEnv(` matches none of them — allow `\)?\s*\(`. This silently under-counted the OTel surface as 20 instead of 25 for several tags.
- Registries are built from spreads and `new Set([...])`, not flat literals. Resolve `...REF` transitively or the big sets collapse (the 101-name provider-sensitive set scans as 22) and the largest ones are missed entirely.
- Filtering an accessor-read scan to names in the typed set reports **zero** inert-namespace reads, because the inert namespace's map is empty and its names have no typed declaration. Count inert reads unfiltered, or you will "discover" that the always-undefined quirk was fixed when it was not.
- zsh gotchas in the REPL: `"$t:cli.unpack.js"` applies zsh's `:c` history modifier — always brace as `"${t}:cli.unpack.js"`; and noclobber makes `>` fail on an existing file, so use `>|` when re-extracting a bundle.
- `tengu_*` names are GrowthBook feature flags, not env vars and not config keys; an unset tri-bool env var usually defers to one (`<accessor>.X ?? gate("tengu_...", false)`).
- **From 2.1.242 `cli.unpack.js` is an ESM re-bundle** of the code-split payload in `bin/claude.exe`: every module is an IIFE in `__B`, imported as `var { exp: local } = __m(path)`, and names are module-local (`le`, `a`, `D` are defined in dozens of unrelated modules). Every symbol scan must be scoped to the defining module and every module whose import resolves — through each module's final `return { exp: local }` and re-export chains — to the defining module. At 2.1.242-2.1.247 exports were renamed (`N6c: Hi`), so a same-name assumption found **zero** inert reads there; from 2.1.248 imports keep their names. The first module's `// ==== path ====` marker shares a line with the preceding `}`, so match markers anywhere on the line.
- Track registries across tags by **containment** of the previous tag's set first, Jaccard second. Jaccard alone lost the secret registry when it grew 24 -> 95 at 2.1.251 (it picked an unrelated 9-name set).
- Reusable scripts from the 2.1.282 run live in `hack/rederive/` (git-excluded): `derive_env.py` and `derive_cfg.py` (per-tag JSON, both bundle formats, module-aware resolver), `analyze_env.py` (union, registry matching; update `SEED` to the previous tag's registry keys first), `helperforms.py`, `constkey.py`, `classify.py`, `ctx.py`, and `check_changes.py` (step 5's completion check, takes the ENV.md path). The derivation scripts take `REDERIVE_WORK` (bundles in `$REDERIVE_WORK/b/<tag>.js`).

## 1. Preflight

`package.json` version equals the version string inside `cli.unpack.js`. Each artifact's diff base is its own previous documented version — the `(vX.Y.Z)` in the titles of ENV.md and BETAS.md, the `version` in each schema's provenance sidecar (`<schema>.provenance.json` beside it) — and the four can differ: at 2.1.282 ENV.md and claude-code.schema.json started from 2.1.237 and the settings schema from 2.1.258, while BETAS.md still documented 2.1.280. If npm lists releases newer than the working tree, the import runs first (`bash init.bash`) — a separate workflow, not part of this skill.

## 2. Resolve this tag's anchors

- **Config anchors resolve by NAME.** Locate `GLOBAL_CONFIG_KEYS: () => <sym>` (CommonJS) or `GLOBAL_CONFIG_KEYS: <sym>,` with no arrow (the ESM facade's return object, `chunk-f1kpzeqh.js` at 2.1.282) and read the enclosing block, then resolve each symbol to its defining module. It also names three extra mutators (`saveGlobalConfigDurably`, both `…SyncForExit`) that the write scan must cover. In the CommonJS format take the definition nearest the block: at 2.1.240 `_ep` is also assigned `{}` in nine nested scopes. The block: it names `getGlobalConfig`, `saveGlobalConfig`, `getCurrentProjectConfig`, `saveCurrentProjectConfig`, `DEFAULT_GLOBAL_CONFIG`, `DEFAULT_PROJECT_CONFIG`, `deleteCurrentProjectConfigFields`, `isGlobalConfigKey` and the rest. One lookup replaces all content-guessing.
- **Env anchors resolve by CONTENT.** The builder is the object literal matching `{str:…, bool:…, triBool:…, int:…, enum:…}`; the accessor is the identifier most often preceding known variable names.
- Re-resolve the name registries the same way each tag: settings-injectable, subprocess-forward (or -strip), provider-sensitive, proxy/host-managed, secret-redaction.

The previous tag's anchors and line numbers live in the artifacts' own headers ("How this was derived" in ENV.md and BETAS.md; each schema's provenance sidecar). Those headers and sidecars are the anchor log: steps 5-8 write the fresh anchors back there for the next run. Settings-schema anchors resolve inside step 7, beta anchors inside step 8.

## 3. Extract the env surface — five access forms

A `process\.env\.NAME` grep alone under-reports by roughly a third and produces false removal claims. Scan all of:

1. **Typed declarations** — `SYM = <builder>.str()|bool()|triBool()|int({min,max,digitsOnly})|enum([...])`, exported as `NAME: () => SYM`, consumed as `<accessor>.NAME ?? default`. The `int({...})` argument carries constraints; the default comes from the `??` at the call site.
2. **Direct reads** — `process.env.NAME`, `process.env?.NAME`, `process.env['NAME']` (mostly dynamic, but at least one literal: `ANTHROPIC_LOG`), and bound aliases after destructuring (`Boolean(e.TERMINUS_SUBLIME)`).
3. **Bundled-SDK readers whose key is a parameter** — OpenTelemetry's `getStringFromEnv`, and the runtime-agnostic `globalThis.process.env?.[e]` reader with a Deno fallback. Variables served only by these are invisible to literal greps.
4. **Object keys and registries** — `{ UV_NATIVE_TLS: "true" }` hides real variables from quoted-string regexes; registry-only names (stripped from child envs, redacted as secrets, settings-injectable) are live — describe them by mechanism, not as knobs.
5. **Registry-and-inert-only names** — names with no typed declaration and no literal `process.env` read, reachable only through the inert accessor or a registry. The union must be built from all five sets, and the registry and inert sets diffed as first-class surfaces, not consulted only to annotate rows. At 2.1.234 three `CLAUDE_CODE_EVAL_*` knobs landed in exactly this form; a four-form union reports them as absent while they ship in the bundle. Diff the registries and the inert-read set against the previous tag every run.

Forms added at 2.1.282, each of which had silently hidden names: the Anthropic SDK reader's *call sites* (catalog them — three were never rowed); the Azure MSAL constants map `process.env[w.IDENTITY_ENDPOINT]` (seven names never rowed); the case-tolerant lookup helpers `xF(env, "NAME")` / `fa(env, "NAME")` (from 2.1.247); the capability-checked engine call `env.get("NAME")` (from 2.1.273; its host handler pins `USER_TYPE` to `"external"`); literal-name loops over `process.env[k]`. Still unscanned, and found only by hand while drafting rows: env parameters defaulting to `process.env` (`n = e?.env ?? process.env; n.ZDOTDIR`), computed accessor keys (`a[name]`), and local helper lambdas (`Ce("GIT_CONFIG_PARAMETERS")`). The builder gained a sixth kind, `rawStr` (untrimmed, empty != unset), at 2.1.246.

Forms added at 2.1.301, each of which broke a scan outright:

- **The accessor factory gained a third, defaulted parameter at 2.1.299** (`Qle(t, o, lazy = <parse>(process.env.CLAUDE_CODE_LAZY_ENV_GETTERS))`), and with it a Proxy mode. A factory pattern that expects exactly two parameters finds no factory, which means no namespaces and therefore **zero inert reads**. That is the false "quirk fixed" result in a new disguise. `derive_env.py` now accepts extra parameters.
- **Inline shape declarations** (from 2.1.299): `{ NAME: <builder>.rawStr(), … }` passed straight to the factory, with no export map. The invariant becomes raw invocations = symbol-bound declarations + inline keys. Three of the four inline TLS names are also declared in the main maps, so distinct names = symbol-bound + 1. A name declared in two places can have two kinds; record both.
- **Reads that cannot run.** The tool-server namespace's consumers sit behind `yGe()`, which is `function yGe() { return false; }` in the shipped build. Those variables read correctly but have no effect. Before calling a new read "working", check every gate up to the entry point.
- **A process object's own environment** (`this.proc.env.X`) is another unscanned read form, alongside the computed-key reads over a name list (`qe[n]`).
- **The settings-`env` drop sets** (`j`, `X`, `J`, which share the "no settings file can set this key" warning) contain spreads of compiled-out empty arrays (`...Ee` with `var Ee = []`). Resolve spreads before stating a size.

**Completion: the export-map-mapped declaration count plus the inline shape keys equals the raw builder-invocation count (`rg -c`), exactly.** A mismatch is a regex bug, not rounding.

## 4. Diff against the previous tag

Extract the previous bundle with `git show`, derive the same sets there, and diff the sets, classifying each change:

- **Added** = zero whole-token occurrences at the diff base and on the surface at the new tag; its release is the first tag at which a scanned read form reaches it. A name that already occurs at the base and first joins the surface in the range is *newly read*, not added; one that joins and leaves the surface within the range is *added and removed within the range*.
- **Removed** = zero occurrences bundle-wide at the new tag. A lost typed declaration whose name survives in a registry is a *partial removal* (still settings-injectable) — report it separately, never as removed.
- **Unconsumed** ("declared but never consumed") = the name occurs exactly once bundle-wide, which can only be its export-map entry. This criterion detects a second *occurrence*, not a *read*: for every name leaving the set, dump ±60 chars of context around each occurrence before claiming it came alive — a registry addition, or a runner *writing* the name as a child-env object key, is not a consumer.
- **Type/enum drift** — compare builder kind and constraint argument for every carried-forward name.
- **New subsystems** (60 variables can land in one release): grep `[env: NAME` — the bundle ships its own `--help` text; lift those authoritative descriptions instead of inferring. Classify by access form: `process.env` reads are operator knobs; names appearing only as object keys in a child environment are injected outputs, not inputs.

## 5. Write ENV.md

- Insert a **"Changes since v\<prev\>"** section directly above the newest existing one (after *Reading the Type column*). Its layout:
  - **Summary**: `| Change | Count | Detail |`, one row per count that moved, plus `Variables added to the bundle`, `Existing tokens that became env reads` and `Variables removed from the bundle` always, at 0 when nothing changed. The full-surface row closes as previous + added + newly read − removed − left the surface (still present) == new, and the unconsumed and inert-namespace rows as previous + joined − left == new. The typed-declarations Detail cell carries the chain of counts, one link per release whose count changed (`881 -> 889 (2.1.238) -> 907 (2.1.239) -> … -> 1063 (2.1.282)`). Registry sizes go in `### Registry changes`.
  - **`### Added`**: `| Variable | Added in | Type | Description |`, one row per added name, registry-only names included (2.1.251's 57 third-party credentials are 57 rows). Type is the name's catalog Type cell verbatim; Description condenses its catalog row, drops the **New at** marker and cites only bundle lines that row cites.
  - **`### Existing tokens newly read`**: `| Variable | Newly read in | Type | Description |`, filled the same way.
  - **`### Removed`**: `| Variable | Removed in | Note |`.
  - The three per-name tables sort by release, then by name in byte order.
  - One subsection per other change class: `### Partial removals and lost readers`, `### Added and removed within the range` (`| Variable | Entered | Left | Form while present | At <new tag> |`), `### Retyped` (`| Variable | Release | Was | Now |`), `### Registry changes` (`| Registry | Size | Changes by release |`) and `### Inert namespace`.
- Update the title `(vX.Y.Z)`, the derivation header (counts, fresh anchors with line numbers), and the catalog: rows for additions, each Description opening with `**New at <release>.**`, a marker kept for added names (a newly read name's row says `**Newly read at <release>.**`), zero-occurrence names moved to *Removed / Legacy*, and the catalog row of **every** variable whose status changed — a change-log entry alone leaves the main table stale.
- **Audit every "no consumer" row** against the fresh unconsumed set; a claimed-dead-but-consumed row is a defect (this caught `MCP_DISCOVERY_CACHE`, documented dead but actually read to disable the MCP discovery cache).
- Keep the catalog's existing column layout and per-row `line NNNNN` citations — they record the authoring tag, per the header's provenance note.

**Completion: `hack/rederive/check_changes.py ENV.md` passes, and the `### Added`, `### Existing tokens newly read` and `### Removed` names equal step 4's added, newly read and removed sets.**

## 6. Write claude-code.schema.json

Target: `.agents/assets/claude-code.schema.json`, the schema of `~/.claude.json`.

- **Scan the WRITE surface, not only the read surface.** Enumerate every key assigned inside a `<globalMutator>(e => ({...e, KEY: ...}))` patch (and the project equivalent) and union it with the read scans. At 2.1.236 two of five new keys (`fullscreenBootStrikes`, `fullscreenBootPending`) never appear as a chained getter read at all — they are reached through a reconciler that takes the config object as a parameter — so reads alone found 3 of 5 and the alias pass none. The write scan is noisy by construction (balancing into nested literals yields their inner keys too: 52 unmodelled names, 5 real). Its reliable false positives are the inlined version banner (`BUILD_TIME`, `GIT_SHA`, `VERSION`, `PACKAGE_URL`, …) and sub-fields of modelled objects; the cross-tag occurrence count is the test for newness.
- **Two key surfaces, not one.** Global keys go through the global getter/mutator; per-project keys through a different getter/mutator pair. Enumerate every `<globalGetter>().KEY` and `<projectGetter>().KEY` read plus every `projects[...]` member access, subtract the modelled sets, and hand-check the remainder — short getter symbols collide with unrelated chains (`.catch`/`.then` appear as phantom keys; 2.1.232's getter was literally `or`). Skipping the per-project surface once cost 11 keys.
- **The alias pass is not optional — it has been the sole source of the delta two tags running.** The chained scan misses `let e = <getter>(); … e.KEY`, which is how `summonSidKey` (2.1.229) and `remoteControlMachineId` before it were written. Collect `<v>.KEY` in a bounded window (1500 chars) after every `let|const|var <v> = <getter>()`. It is noisy by design — ~40% of hits are sub-fields of unrelated objects — so hand-check the shortlist rather than trusting or discarding it wholesale.
- A key *leaving* the chained-getter set is not evidence of removal either, and this has now fired twice (`cachedExperimentFeatures`, then `remoteControlSurfacesSeen` at 2.1.237, 4 occurrences -> 2). The reader may take the config object as a **parameter** (`PSc(e) { let t = e.KEY; … }`) or through injected dependencies. Check the occurrence count, never the read shape.
- A name newly appearing in the chained-getter set is **not** evidence of a new key: it may be an existing key that merely gained a directly-chained read site alongside its aliased one. Check occurrences at the previous tag before adding a property.
- **Purged keys are dead.** The write path destructures away deprecated globals; the load path deletes others. A key whose only occurrences sit inside a purge function is not a property. Test a discriminating inner field, never the container word (`companion` false-positives against a Kotlin keyword list; `hatchedAt` decides it).
- **Type from the writer, not the parameter name.** A mapValues writer means object-map, not array (`lastModelUsage`); `activeWorktreeSession` is an object of worktree restore state, not the session-id string its parameter name suggests. Fields copied from server payloads need `null` in their type.
- Every property carries a `description` stating the inferred meaning, and a `default` stating whether the key is seeded at file creation or read with a code-level `??` fallback. Keep `additionalProperties: true` — real configs retain keys from removed features.
- Split schema text from provenance exactly as `json-schema-derive-claude-code`'s Output section defines: descriptions say what a key does for someone reading or editing `~/.claude.json`, and every line citation, symbol, read or write site and note on how a key was found goes to `.agents/assets/claude-code.schema.provenance.json` under the node's JSON pointer.
- Update the sidecar's `comment` with the fresh anchors, the delta since its diff base (step 1), the keys read through the settings reader rather than the global getter (step 7 checks them against the settings schema), and any newly learned trap.
- **Completion: a real `~/.claude.json` validates** (a `uv run --script` one-off with `jsonschema`) with only the two known benign errors remaining — bare-string `lastOnboardingVersion` / `lastReleaseNotesSeen` written by older releases. Confirm every other mismatch against the bundle before "fixing" it: local configs carry keys written by older releases, and the bundle, not the file, is authoritative. And `hack/rederive/check_schema_prose.py .agents/assets/claude-code.schema.json` reports 0 hits.

- **Audit coverage in both directions before claiming it.** The derived surface must be checked name-by-name against the artifact's own rows. At 2.1.237 this exposed that only 6 of 31 inert-namespace variables had ever had a catalog row, despite the header claiming for several revisions that they were documented individually.

## 7. Write claude-code.settings.schema.json

Target: `.agents/assets/claude-code.settings.schema.json`. Invoke `json-schema-derive-claude-code` with both arguments, `settings .agents/assets/claude-code.settings.schema.json`, and follow it in full; it derives one tag. Pass the output path even though it matches the sub-skill's default: this file, not the sub-skill, decides the artifact's name. This step adds the per-release layer:

- **Snapshot the base first.** Before regenerating, flatten the existing artifact's property tree to dotted paths (`permissions.defaultMode`, `sandbox.filesystem.allowWrite`, …) and record its version from its sidecar's `version`. That set, at that version, is the diff base.
- **Diff the flattened trees.** After regenerating, flatten again and classify every change: path added, path removed, type or enum drift, default drift, and `x-internal` / `x-undeclared` flips. One Zod execution at this tag suffices: attribute each added or removed path to a release with the leaf key's cross-tag occurrence count, as in step 4. Count a key at a tag only where it occurs as a schema property key, not inside a `.describe()` string.
- **Cross-check the file boundary.** The keys claude-code.schema.provenance.json's `comment` records as settings.json keys (at 2.1.282: `alwaysThinkingEnabled`, `showThinkingSummaries`, `teammateMode`) are properties here, and every docs Scope of "Global config" lives in claude-code.schema.json instead.
- Add the base version and the release delta to the sidecar's `comment`, next to the anchors `json-schema-derive-claude-code` records.

**Completion** — all four hold:

- `json-schema-derive-claude-code`'s five checks pass; the real `~/.claude/settings.json` validates with **0** errors (no benign exceptions here, unlike step 6).
- The flattened path counts close exactly: base count + added − removed == new count.
- Every added or removed dotted path appears in the sidecar's `comment` delta with the release it landed in.
- The sidecar's `version` is this tag and its `comment` names the base version.

## 8. Write BETAS.md

Target: `BETAS.md` at the repo root, the catalog of every value the bundle can place in the `anthropic-beta` request header, when Claude Code sends it and what it enables. Keep its sections and column layout. Read [`betas-anchors.md`](betas-anchors.md) beside this file before resolving anything: it names every place a value enters or leaves a request (registry, rule arrays, input paths and filters, per-request adds, the session latch, endpoint betas), with the 2.1.282 symbols.

Diff against the diff base (step 1) by beta value, not by registry symbol or name: values added or removed, registry names renamed, `null` slots gained or lost, *Sent when* conditions changed, provider-allowlist membership changed. Attribute each added or removed value to a release by its whole-string count across the per-tag bundles, as in step 4.

Cross-check the description of every added value and of every row whose condition changed with grounded search (the `mcp-gemini-google-search` MCP server), and record the outcome in the **Source** column: `public` when external documentation agrees with the code, `code` when the bundle is the only evidence. For internal betas search returns confident, invented text; where it contradicts the bundle, the bundle wins and the contradiction goes under *Notes on external descriptions*.

Insert a **"Changes since v\<prev\>"** section directly above the newest existing one, or above *Messages API betas (central registry)* when there is none: a `| Change | Count | Detail |` summary (values added, values removed, and the distinct total closing previous + added − removed == new); `### Added` (`| Beta | Added in | Sent when | Description |`, one row per added value, sorted by release, then by value in byte order, both last cells condensed from the value's catalog row, whose *Used by* or *Endpoints* cell fills *Sent when* where the row has none); `### Removed` (`| Beta | Removed in | Note |`); and one subsection per other change class above (renamed registry names, `null` slots, changed *Sent when* conditions, provider-allowlist membership). Then update the title version, the "last updated" date (from `date`), every count, every line citation and the anchors in "How this was derived".

**Completion** — all six hold:

- Every hyphen-joined `<name>-YYYY-MM-DD` or `<name>-YYYYMMDD` token (`<name>` is hyphen-joined alphanumeric segments, digits included; the date is a real calendar date) inside any string or template literal belongs to a catalogued beta, a Claude model id (non-canonical forms included, such as `claude-4-opus-20250514` and the unprefixed `sonnet-4-5-20250929`), or an *Excluded lookalikes* row.
- The catalog rows are exactly the non-null registry values plus the endpoint-only values (those the header-keyed registry map does not resolve), each with a whole-string occurrence at this tag.
- The counts close: factory calls − out-of-list calls == list slots − `null` slots == registry values (42 − 2 == 42 − 2 == 40 at 2.1.282), the `null` count appears in "How this was derived", the intro's distinct count equals the row total, previous + added − removed == new, and the `### Added` and `### Removed` row counts equal the summary's added and removed counts.
- Every *Sent when* or endpoint cell states the condition at every rule, push and latch-mark site that adds that value at this tag, and at every site that removes it (rejections, strips and filters, latch rebuilds), and cites those lines.
- The *How users can set betas* rows cover every input path `betas-anchors.md` names, each with every gate on that path (the downstream filters belong in *Provider filtering*), the *Provider filtering* sets equal the sets resolved at this tag member for member, and every line BETAS.md cites was read at this tag.
- Every row's Source is `public` or `code`; every `code` description names a body field, header, error string or condition that a cited line shows; every contradiction search produced is listed under *Notes on external descriptions*.

## 9. Close out

The headers of ENV.md and BETAS.md and the two schema sidecars carry this tag's version and fresh anchors, and every count stated in any of them matches a raw count (`rg -o … | wc -l`, a distinct-string count `rg -o … | sort -u | wc -l`, a tokenizer count, or the flattened-tree count). Report the derived deltas to the user per artifact: every added, removed, partially removed or drifted name, key, path or beta value, with the version it landed in.
