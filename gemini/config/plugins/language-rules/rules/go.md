---
trigger: glob
description: Go language coding standards, formatting, Go 1.27+ idioms, and testing patterns.
globs: "**/*.go, **/go.mod, **/go.sum, **/go.work"
---

# Go Coding Guidelines

## General Rules

* **Use the latest version of the Go language currently available.**
  - Use at least 1.27 or higher.
* **Respect the Google Go Style Guide:**
  - https://google.github.io/styleguide/go/guide
  - https://google.github.io/styleguide/go/decisions
  - https://google.github.io/styleguide/go/best-practices
* **Use `any` instead of `interface{}`.**
* **Use generic types when it makes sense.**
* **Follow Go formatting with `gofmt -s -w .` and `gofumpt -w -extra .`**
* **Keep `func` signature parameters on a single line — never wrap arguments across multiple lines.**
  - Applies to function and method declarations. Prefer a long line, shorter parameter names, or grouping same-type parameters (`a, b string`) over inserting line breaks inside the parameter list.
* **Always use the `modernize -fix -test ./...`.**
* **Always run `goimports-rereviser` as part of formatting Go code, every time:**
  `goimports-rereviser -project-name=<module_name> -use-cache -cache-fast-skip -rm-unused -set-alias -recursive .`
  - `<module_name>` is the `module` path from the target's `go.mod` (e.g. `github.com/gaudiy/ai-gateway`); it is
    what the tool uses to put the module's own imports in their own group.
  - The binary is `goimports-rereviser` (the fork with `-use-cache` and `-cache-fast-skip`), not the older
    `goimports-reviser`, which lacks `-cache-fast-skip`.
  - Run it from the module root (`.`), after `gofumpt -w -extra .` and `modernize -fix -test ./...`; it groups and
    aliases imports and removes unused ones, and skips files its cache knows are unchanged. Workers that edit Go
    files run it too, scoped to the module they edited.
* **At the end of every implementation, run `gopls check` over every Go file of the module at hint severity, and fix
  what it reports:**
  `gopls check -severity=hint $(go list -f '{{ $dir := .Dir }}{{ range .GoFiles }}{{ printf "%s/%s\n" $dir . }}{{ end }}{{ range .TestGoFiles }}{{ printf "%s/%s\n" $dir . }}{{ end }}{{ range .XTestGoFiles }}{{ printf "%s/%s\n" $dir . }}{{ end }}' ./...)`
  - Run it from the module root, as the last step of the implementation, after the formatters above. `gopls check`
    takes file names, not package patterns, so the `go list` template passes every file of every package: the
    package's own files, its test files and its external test files.
  - `-severity=hint` is required: the default is `warning`, which hides the hints (modernizations, unused code,
    deprecated APIs, inefficient string building).
  - A hint against code that is written that way on purpose is not fixed: keep the code, and state the reason in a
    comment beside it (for example clearing a deprecated `http.Transport` hook so that it cannot bypass a guarded
    dialer).
* **Actively use third-party packages when performance or another requirement calls for them.**
  - However, prefer standard packages when they already provide the same behavior.
  - Use `encoding/json/v2` and `encoding/json/jsontext` instead of `encoding/json`.
    - **Use `omitzero` instead of `omitempty` in json struct tags.**
      - For detailed decision criteria (`time.Time`, structs, empty vs `nil` slices/maps, and zero-valued primitives), read `/Users/zchee/src/github.com/zchee/agent/agent/instructions/go/json-omitempty-omitzero.md`.
  - **When migrating `go.yaml.in/yaml/v3` (or `gopkg.in/yaml.v3`) to `go.yaml.in/yaml/v4`, migrate the API too, not
    only the import path.** Follow https://github.com/yaml/go-yaml/blob/main/docs/v3-to-v4-migration.md:
    `Unmarshal` → `Load`, `Marshal` → `Dump`, `NewDecoder`/`Decode` → `NewLoader`/`Load`,
    `NewEncoder`/`Encode` → `NewDumper`/`Dump`.
    - **Why:** v4 keeps `Marshal`/`Unmarshal` only as v3-compatible wrappers; an import-only swap leaves the code
      on the legacy API.
    - **How to apply:** `Dump` and `Load` use the v4 defaults (indent 2, compact sequences, single quotes, stricter
      loading), unlike v3. Where the emitted bytes matter (checked-in files, hashes, golden tests), pass the options
      explicitly (`yaml.Dump(v, yaml.WithV3Defaults(), yaml.WithLineWidth(-1))` reproduces v3 `Marshal`), and prove
      it with a byte comparison of v3 and v4 output over the real inputs before you switch.
* Please write beneficial test code that shows common patterns in the Go language.
* **Always end godoc comments with a period.**
* Avoid `No newline at end of file` git error.

## Modern Go Idioms (Go 1.27+)

When the target module's `go` directive and toolchain support modern language or
standard-library features, prefer the modern idiom over older compatibility
patterns. Do not "simplify" these back to pre-1.22/pre-1.24 forms.

* **Benchmarks should prefer `for b.Loop() { ... }` over `b.ResetTimer()` plus
  `for i := 0; i < b.N; i++` when using a Go version that supports it.**
  - Do setup and warmups before the loop; `b.Loop()` handles timer boundaries
    and keeps loop-body values alive so benchmark bodies are not optimized away.
  - Do not mix `b.Loop()` with an explicit `b.N` loop in the same benchmark.
* **Prefer allocation-free iterator helpers when only iterating results.**
  - Use `strings.FieldsSeq`, `strings.SplitSeq`, and related `Seq` APIs instead
    of `strings.Fields`/`strings.Split` when a temporary slice is unnecessary.
* **Prefer `strings.Cut`, `strings.CutPrefix`, and `strings.CutSuffix` over
  `Index`/manual slicing or `HasPrefix`+`TrimPrefix` pairs.**
  - These APIs make the found/not-found case explicit and avoid duplicated
    scans or fragile index arithmetic.
* **Prefer `slices.Clone(s)` over `append([]T(nil), s...)` for shallow slice
  copies.**
  - `slices.Clone` states intent directly and preserves nilness.
* **Prefer built-in `min` and `max` over manual clamp branches for ordered
  values.**
  - Example: `keyLen := max(tokenEnd-start-2, 0)` is clearer than assigning and
    then correcting negative values.
* **Prefer `for range n` for fixed-count loops when the counter value is unused,
  and use `for i := range n` when the integer index is useful.**
  - This is clearer than hand-written `for i := 0; i < n; i++` loops for simple
    counts.
* **Do not add range-variable shadow copies such as `tt := tt`, `entry := entry`,
  or `c := c` solely for subtests or closures in Go 1.22+ modules.**
  - Modern Go creates per-iteration loop variables, so those shadows are
    obsolete noise unless there is a separate semantic reason.
* **In Go 1.27+ modules, keyed struct literals may use promoted field selectors
  for embedded struct fields when the selector is unambiguous and non-overlapping.**
  - Example: prefer `JSONRPCError{Message: msg, Code: code}` over spelling the
    embedded field only to set `AppServerError.Message`, when that is the
    intended public shape.

## Testing Patterns

Implement the general logic that is correct for every valid input; do not hard-code values or write a solution that only fits the test inputs. Tests verify correctness, they do not define the solution. If the task is infeasible or a test is incorrect, say so instead of working around it.

Here are some code-level rules:

* Please write beneficial test code that shows common patterns in the Go language.
  - When evaluating test gaps or coverage targets, read `/Users/zchee/src/github.com/zchee/agent/agent/instructions/code-coverage-best-practices.md`.
- Use `gocmp "github.com/google/go-cmp/cmp"` for test assertions.
  - Don't use `github.com/stretchr/testify`.
- For tests that require an API key, first implement mock tests, and then implement test cases that actually make API calls controlled by environment variables or similar methods.
* Use `{t,b}.Context()` instead of `context.Background()`.
* Test cases are defined as: `tests := map[string]struct{...}{...}`
  - The string key is the test case name, prefixed with the expected outcome as in the example below (`success: ...`, `error: ...`)
  - This applies to all test types: unit tests, integration tests, E2E tests
  - Example:
    ```go
        tests := map[string]struct {
            input    string
            expected string
        }{
            "success: basic case": {
                input:    "hello",
                expected: "HELLO",
            },
            "error: empty input": {
                input:    "",
                expected: "",
            },
        }
    ```

## GitHub Actions

* **`actions/setup-go@v7` always gets `check-latest: true` in its `with` block.**
  - Applies to every workflow step that sets up Go, new or edited, whichever way the version is given
    (`go-version` or `go-version-file`).
  - What the option does: without it the action uses a Go version already cached on the runner when that
    version satisfies the requested one; with it the action resolves the newest released version that
    satisfies the request and downloads it when the cached one is older.
  - Example:
    ```yaml
    - name: Set up Go
      uses: actions/setup-go@v7
      with:
        go-version-file: go.mod
        check-latest: true
    ```
