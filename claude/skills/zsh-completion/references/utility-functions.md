# Compsys Utility Functions Reference

This file covers the high-level utility functions from Chapter 20.6 of the Zsh manual.
These are the functions you'll use most when writing completion scripts.

For the HTML source: `/opt/homebrew/share/zsh/htmldoc/Completion-System.html`

## _arguments (full reference)

The primary function for command completion. Parses option and argument specifications.

### Signature

```
_arguments [-nswWCRS] [-A pat] [-O name] [-M matchspec] [:] spec ...
_arguments [opt...] -- [-l] [-i pats] [-s pair] [helpspec ...]
```

### Options to _arguments

| Option | Description |
|--------|-------------|
| `-s` | Enable single-letter option stacking (`-abc` = `-a -b -c`) |
| `-S` | Stop completing options after `--`, ignore the `--` |
| `-w` | With `-s`, allow stacking even when options take arguments |
| `-W` | Extends `-w`: complete options after inline args |
| `-C` | Modify `curcontext` for `->state` actions |
| `-R` | Return 300 instead of 0 when `$state` is set |
| `-A pat` | No options after first non-option matching `pat` |
| `-O name` | Pass array elements as args to action functions |
| `-M matchspec` | Match spec for options/values (default: `r:|[_-]=* r:|=*`) |
| `-n` | Set `NORMARG` to position of first normal argument |
| `-0` | Use NUL separator in `opt_args` instead of colon |

### Spec Forms

**Positional arguments:**
```
n:message:action       # nth positional (required)
n::message:action      # nth positional (optional)
:message:action        # next positional (required)
::message:action       # next positional (optional)
*:message:action       # all remaining
*::message:action      # remaining (words/CURRENT = non-option args only)
*:::message:action     # remaining (words/CURRENT = this spec's args only)
```

**Option specs:**
```
-optname               # option, arg in next word
-optname-              # arg must be in same word (-xARG)
-optname+              # arg in same word or next (-xARG or -x ARG)
-optname=              # arg after = or next word (-x=ARG or -x ARG)
-optname=-             # arg must follow = (-x=ARG only)
*-optname              # option may repeat
-+optname / +-optname  # both -opt and +opt valid
-optname[explanation]  # with description
```

**Option arguments:**
```
:message:action        # required option argument
::message:action       # optional option argument
:*pattern:msg:action   # multiple args until pattern
:*:message:action      # all remaining args for this option
```

**Exclusion lists:**
```zsh
'(-b -c)-a[desc]'                          # -a excludes -b, -c
'(-v --verbose)'{-v,--verbose}'[verbose]'  # short/long mutual
'(- :)'{-h,--help}'[help]'                # - = no more opts, : = no args
'(*)-a[desc]'                             # -a excludes rest-args
'!-old[deprecated]'                       # parsed but not completed
```

**Option groups (mutually exclusive):**
```zsh
_arguments \
  + '(operation)' \
    {-c,--compress}'[compress]' \
    {-d,--decompress}'[decompress]'
# Access: $opt_args[operation--c]
```

**Argument sets (mutually exclusive command modes):**
```zsh
_arguments \
  -a \
  - set1 -c ':arg:(x y)' \
  - set2 -d ':arg:(a b)'
```

### Actions

| Action | Description |
|--------|-------------|
| `(item1 item2)` | Complete from literal list |
| `((item1\:desc1 item2\:desc2))` | List with descriptions |
| `->state` | Set `$state`, return to caller |
| `{eval-string}` | Eval shell code |
| `= action` | Insert dummy word, then do action |
| ` func args...` | Call function (leading space = no auto compadd opts) |
| `func args...` | Call function (compadd opts auto-inserted) |
| ` ` (space) | Display message only |

### State machine variables

When using `->state`, these are set by `_arguments`:

```zsh
local context state state_descr line
typeset -A opt_args

_arguments -C \
  '...' \
  '1:cmd:->commands' \
  '*::arg:->args' && ret=0

# $state       - array of active states
# $state_descr - corresponding messages
# $line        - normal arguments (non-option words)
# $opt_args    - associative array: option -> value
# $context     - context string for each state
```

### Deriving specs from --help

```zsh
_arguments -- \
  '*=FILE*:file:_files' \
  '*=DIR*:directory:_files -/' \
  '*\*:toggle:(yes no)'
```

The `--` form runs the command with `--help` and infers specs.
The helpspecs after `--` provide type mappings for argument placeholders.

Additional `--` form options:
- `-l`: Use long option format
- `-i pats`: Ignore options matching patterns
- `-s pair`: Option/arg separator (e.g., `-s =`)

## _describe

Complete items with descriptions.

```zsh
_describe [-12VJ] [-t tag] description specs... [-- specs...]
```

```zsh
local -a items=(
  'opt1:description one'
  'opt2:description two'
)
_describe 'thing' items

# Multiple arrays with different tags
local -a cmds=('start:start it' 'stop:stop it')
local -a opts=('--force:force it')
_describe 'command' cmds -- opts

# With tag for zstyle control
_describe -t commands 'command' cmds
```

## _alternative

Offer completions from multiple sources with different tags.

```zsh
_alternative [-O name] [-C name] spec...
```

Each spec: `tag:description:action`

```zsh
_alternative \
  'users:user:_users' \
  'hosts:host:_hosts' \
  'files:file:_files'

# With literal list
_alternative \
  'actions:action:(start stop restart)' \
  'services:service:_systemd_units'
```

## _values

Complete keyword/value pairs, optionally separated.

```zsh
_values [-s sep] [-S vsep] [-w] name desc...
```

```zsh
# Comma-separated feature flags
_values -s , 'feature' \
  'debug[enable debug]' \
  'verbose[verbose output]' \
  'color[colorize]::when:(auto always never)' \
  'log[log file]:file:_files'

# With = separator for key=value
_values -s , -S = 'settings' \
  'timeout:seconds:' \
  'retries:count:'
```

Value specs follow similar conventions to `_arguments`:
- `name[description]` — simple flag
- `name[description]:message:action` — with required argument
- `name[description]::message:action` — with optional argument

## _files / _path_files

Complete filenames. Prefer `_files` over `_path_files`.

```zsh
_files [-/] [-f] [-g pattern] [-W paths] [-F ignored]
```

| Option | Description |
|--------|-------------|
| `-f` | All files (default) |
| `-/` | Directories only |
| `-g pattern` | Files matching glob |
| `-W paths` | Prepend paths for testing (not inserted) |
| `-F ignored` | Patterns to ignore |

```zsh
_files                        # all files
_files -/                     # directories only
_files -g '*.{go,mod}'        # Go files
_files -W /usr/share/doc      # relative to dir
_files -F '(*.o *.a)'         # ignore object files
```

Also accepts compadd options: `-J`, `-V`, `-1`, `-2`, `-n`, `-X`, `-M`, `-P`, `-S`, `-q`, `-r`, `-R`.

## _pick_variant

Detect command variants (GNU vs BSD, etc.).

```zsh
_pick_variant [-b builtin-label] [-c command] [-r name] \
  label=pattern ... default-label [arg ...]
```

```zsh
local variant
_pick_variant -r variant gnu='(GNU|Free)' bsd unix --version
case $variant in
  gnu)  # GNU-specific options
    args+=('--color[colorize]::when:(auto always never)') ;;
  bsd)  # BSD-specific options
    args+=('-G[colorize]') ;;
esac
```

Results are cached in `$_cmd_variant`. The command can be overridden with `-c`.
Use `-b label` to detect shell builtins.

## _sequence

Complete separated lists using another function for each item.

```zsh
_sequence [-s sep] [-n max] [-d] function [-- args...]
```

```zsh
_sequence -s : _files -/          # PATH-like: colon-separated dirs
_sequence -s , _users              # comma-separated users
_sequence -s , -n 3 _hosts         # max 3 comma-separated hosts
```

`-d` allows duplicate values. Default separator is `,`.

## _multi_parts

Complete path-like strings segment by segment.

```zsh
_multi_parts [-i] sep array
```

```zsh
local -a pkgs=(com.example.foo com.example.bar org.apache.commons)
_multi_parts . pkgs    # completes: com. -> com.example. -> com.example.foo

local -a paths=(/usr/local/bin /usr/local/lib /usr/share)
_multi_parts / paths   # completes each path segment
```

`-i` inserts unique match even if it requires multiple separators.

## _sep_parts

Complete multi-segment strings with separators between arrays.

```zsh
_sep_parts array1 sep1 array2 [sep2 array3 ...]
```

```zsh
_sep_parts '(alice bob)' @ '(example.com gmail.com)'
# Completes: alice@example.com, bob@gmail.com, etc.

local -a users=(root admin) hosts=(web1 web2 db1)
_sep_parts users @ hosts
```

## _guard

Conditionally display completions based on pattern matching.

```zsh
_guard pattern description
```

```zsh
# Only show "numeric value" hint when input looks numeric
_arguments '-n-: :_guard "[0-9]#" "numeric value"'

# Guard for hex values
_guard '[0-9a-fA-F]#' 'hex value'
```

## _message

Display a help message without generating matches.

```zsh
_message [-r] description
```

```zsh
_message 'enter a URL'
_message -r 'pre-formatted message'  # no style lookup
```

Uses the `format` style with `messages` tag.

## _call_program

Run an external command. The command is user-overridable via `zstyle`.

```zsh
_call_program tag command args...
```

```zsh
local -a targets
targets=( ${(f)"$(_call_program targets make -qp 2>/dev/null)"} )
compadd -a targets
```

Users can override via: `zstyle ':completion:*:targets' command 'my-command'`

## _gnu_generic

Quick completion from `--help` output. Register with `compdef`.

```zsh
compdef _gnu_generic mycommand
```

## _regex_arguments / _regex_words

For complex grammars that don't fit `_arguments`.

```zsh
local -a reply
_regex_words mydb-commands 'mydb commands' \
  'add:add an entry:$mydb_add_cmds' \
  'show:show entries'
_regex_arguments _mydb "$reply[@]"
_mydb "$@"
```

## _numbers

Complete numbers with unit suffixes.

```zsh
_numbers [-t tag] [-u units] [-l min] [-m max] [-d default] [-N] [-f] \
  description [suffix...]
```

```zsh
_numbers -u seconds age :s:seconds m:minutes h:hours d:days
_numbers -l 1 -m 100 -f 'percentage'
```

Prefix suffix with `:` for default unit.

## Caching Functions

```zsh
local cache_id="mycmd_completions"
if _cache_invalid $cache_id || ! _retrieve_cache $cache_id; then
  # expensive computation
  local -a completions=( $(mycmd list --all 2>/dev/null) )
  _store_cache $cache_id completions
fi
compadd -a completions
```

- `_store_cache id params...` — save named parameters to cache file
- `_retrieve_cache id` — restore parameters from cache (returns 0 on success)
- `_cache_invalid id` — check if cache needs rebuild (returns 0 if invalid)

Cache directory controlled by `cache-path` style (default: `~/.zcompcache`).
Caching only active when `use-cache` style is set.

## Tag System

Tags classify completion matches. Users configure via `tag-order` style.

```zsh
local expl ret=1

# Register tags
_tags files directories users

# Loop over tag groups
while _tags; do
  _requested files expl 'file' _files && ret=0
  _requested directories expl 'directory' _files -/ && ret=0
  _requested users expl 'user' _users && ret=0
  (( ret )) || break
done
return ret
```

### Key tag functions

- `_tags tag...` — register available tags, start iteration
- `_requested tag [name descr [cmd args...]]` — check if tag is wanted
- `_next_label tag name descr` — iterate over tag labels
- `_all_labels tag name descr [cmd args...]` — shorthand for _next_label loop
- `_description [-x] tag name descr` — set up description for tag

## _all_labels

Convenient wrapper for the `_next_label` loop.

```zsh
local expl
if _requested foo; then
  local -a matches=(one two three)
  _all_labels foo expl 'items' compadd -- $matches
fi
```

## _requested

Test if a tag has been requested and optionally complete in one call.

```zsh
# Simple test
if _requested files; then
  _files && ret=0
fi

# Test + complete in one call
_requested files expl 'file' _files && ret=0
```

## _normal

Standard function for completing in normal command contexts.
Used internally but useful when re-dispatching after modifying `$words`.

```zsh
# Strip precommand and re-dispatch
words=(${words[2,-1]})
(( CURRENT-- ))
_normal -p $service
```
