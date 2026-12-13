# Compsys Builtin Commands Reference

This file covers the low-level completion builtins: `compadd`, `compset`, condition codes,
and match specifications. These are documented in Zsh's Chapter 19 (Completion Widgets).

For the HTML source: `/opt/homebrew/share/zsh/htmldoc/Completion-Widgets.html`

## compadd

The core builtin for adding completion matches. Returns 0 if at least one match was added.

The completion code breaks each match into seven fields:
`<ipre><apre><hpre><body><hsuf><asuf><isuf>`

### Flags

| Flag | Description |
|------|-------------|
| `-P prefix` | String inserted before match (not part of match, not quoted) |
| `-S suffix` | String inserted after match (not part of match, not quoted) |
| `-p hidden-prefix` | Part of match but hidden in listings |
| `-s hidden-suffix` | Part of match but hidden in listings |
| `-i ignored-prefix` | Inserted before `-P`, from IPREFIX |
| `-I ignored-suffix` | Like `-i` but for suffix |
| `-a` | Treat completions as array names, use their values |
| `-k` | Treat completions as assoc array names, use their keys |
| `-d array` | Per-completion display strings |
| `-l` | With `-d`, list one per line instead of columns |
| `-o [order]` | Sort order: `match`, `nosort`, `numeric`, `reverse` |
| `-J group` | Sorted group name |
| `-V group` | Unsorted group name (same as `-J` + `-o nosort`) |
| `-1` | With `-V`, remove only consecutive duplicates |
| `-2` | With `-J`/`-V`, keep all duplicates |
| `-X explanation` | Header text above group (supports `%B`, `%S`, `%U`, `%F`, `%K`) |
| `-x message` | Like `-X` but shown even with no matches |
| `-q` | Auto-remove `-S` suffix on blank/same-char |
| `-r remove-chars` | Remove `-S` suffix when next typed char is in class |
| `-R remove-func` | Call function to decide suffix removal |
| `-f` | Mark matches as filenames (enables LIST_TYPES indicators, auto `/`) |
| `-e` | Mark matches as parameter names (enables AUTO_PARAM_SLASH/KEYS) |
| `-W file-prefix` | Prepend to match for file testing (with `-f`) |
| `-F array` | Patterns of completions to ignore |
| `-Q` | Don't quote metacharacters when inserting |
| `-M match-spec` | Local match specification (may be repeated) |
| `-n` | Add matches but don't list them |
| `-U` | Add all completions unconditionally (no matching) |
| `-O array` | Store matching completions in array instead of adding |
| `-A array` | Like `-O` but stores internally-generated strings |
| `-D array` | Remove non-matching elements from array |
| `-C` | Add special "all matches" completion |
| `-E number` | Add empty matches for layout (implies `-V -2`) |
| `--` | End of flags |

### Examples

```zsh
# Basic completion with display strings
local -a matches=(foo bar baz)
local -a descs=('foo - first option' 'bar - second option' 'baz - third option')
compadd -d descs -a matches

# With prefix and auto-removable suffix
compadd -P 'http://' -S '/' -q -- example.com github.com

# File completions relative to directory
compadd -f -W /usr/local/bin -- $files

# Explanation header
compadd -X 'Available targets:' -- clean build test

# Unsorted group with ordering preserved
compadd -V 'recent' -o nosort -- $recent_items
```

## compset

Modifies the special parameters (PREFIX, SUFFIX, IPREFIX, ISUFFIX, words, CURRENT).
Returns 0 if the test succeeds and parameters were modified.

### Forms

| Form | Description |
|------|-------------|
| `compset -p number` | Move first N chars from PREFIX to IPREFIX |
| `compset -P [n] pattern` | Move PREFIX matching pattern to IPREFIX (longest match; `n` for nth match) |
| `compset -s number` | Move last N chars from SUFFIX to ISUFFIX |
| `compset -S [n] pattern` | Move SUFFIX matching pattern to ISUFFIX |
| `compset -n begin [end]` | Remove words before `begin` (and after `end`) from `$words`, adjust `$CURRENT` |
| `compset -N beg-pat [end-pat]` | Like `-n` but matches patterns in `$words` |
| `compset -q` | Split current word on spaces (respecting quotes) into `$words` |

### Examples

```zsh
# Strip everything up to and including '=' from prefix
if compset -P '*\='; then
  # Now complete the value after '='
  _files
fi

# Strip the first match of '=' (not the longest)
compset -P 1 '*\='

# Handle key=value pairs
if compset -P '*\='; then
  _values_for_key "${IPREFIX%=}"
else
  compadd -S '=' -- ${keys}
fi

# Narrow words array to after a subcommand
compset -N '|'  # narrow to after last pipe
compset -n 2    # remove first word, adjust CURRENT
```

## Completion Condition Codes

For use inside `[[ ... ]]`. These test the same conditions as compset but
do NOT modify the special parameters.

| Condition | Description |
|-----------|-------------|
| `-prefix [n] pattern` | True if `-P` compset test would succeed |
| `-suffix [n] pattern` | True if `-S` compset test would succeed |
| `-after beg-pat` | True if `-N` test (beg only) would succeed |
| `-between beg-pat end-pat` | True if `-N` test (both pats) would succeed |

```zsh
if [[ -prefix *: ]]; then
  # We're after a colon, but don't modify PREFIX
  ...
fi
```

## Completion Special Parameters

These are special inside completion widgets and functions called from them.

| Parameter | Description |
|-----------|-------------|
| `$CURRENT` | Index of current word in `$words` |
| `$PREFIX` | Text from word start to cursor |
| `$SUFFIX` | Text from cursor to word end |
| `$IPREFIX` | Ignored prefix (not part of matching) |
| `$ISUFFIX` | Ignored suffix |
| `$QIPREFIX` | Quoted string prefix (read-only) |
| `$QISUFFIX` | Quoted string suffix (read-only) |
| `$words` | Array of command line words |

### compstate keys

| Key | Description |
|-----|-------------|
| `context` | Overall context: `command`, `condition`, `math`, `redirect`, `value`, etc. |
| `exact` | Set to `accept` if exact match should be accepted |
| `insert` | Controls insertion: `unambiguous`, `menu`, `automenu`, number, `all` |
| `list` | Controls listing: `list`, `autolist`, `ambiguous`; add `force`, `packed`, `rows` |
| `nmatches` | Number of matches added so far |
| `old_list` | `yes` if valid list from previous completion; set to `keep` to reuse |
| `parameter` | Parameter name when completing subscript/value |
| `pattern_match` | `*` if GLOB_COMPLETE set; controls pattern matching |
| `quote` | Quotation character when inside quotes |
| `quoting` | `single`, `double`, or `backtick` when inside quotes |
| `redirect` | Redirection operator when in redirect position |
| `restore` | `auto` by default; unset to prevent parameter restoration |
| `to_end` | When cursor moves to end: `single`, `match`, `always` |
| `unambiguous` | Common prefix of all matches (read-only) |

## Completion Matching Control

Match specifications broaden the default pattern used to filter completions.
Passed via `compadd -M` or the `matcher-list`/`matcher` styles.

Each matcher has the form: `LETTER:word-pat=match-pat`

### Matcher Types

| Matcher | Description |
|---------|-------------|
| `m:wpat=mpat` | For each substring matching wpat, also match mpat |
| `M:wpat=mpat` | Like `m:` but replaces match substring with word's |
| `b:wpat=mpat` | At beginning of word only |
| `B:wpat=mpat` | Like `b:` with replacement |
| `e:wpat=mpat` | At end of word only |
| `E:wpat=mpat` | Like `e:` with replacement |
| `l:\|wpat=mpat` | At left edge |
| `l:anchor\|wpat=mpat` | Left of anchor |
| `r:wpat\|=mpat` | At right edge |
| `r:wpat\|anchor=mpat` | Right of anchor |
| `x:` | Stop processing (override point) |

### Common Match Specs

```zsh
# Case-insensitive completion
m:{[:lower:]}={[:upper:]}

# Case-insensitive both ways  
m:{[:lower:][:upper:]}={[:upper:][:lower:]}

# Partial word matching on - and _
r:|[_-]=* r:|=*

# Substring matching (complete anywhere in string)
l:|=* r:|=*

# Complete dot-separated segments
r:|.=*

# CamelCase completion: fB -> fooBar
r:?||[[:upper:]]=*
```

Uppercase matchers (M, B, E, L, R) replace the matched portion with the word's
text. Lowercase matchers take precedence when both match.

Patterns support `?`, `[...]` bracket expressions, and `{...}` brace expressions.
Brace expressions map elements positionally (unlike brackets which match any).
