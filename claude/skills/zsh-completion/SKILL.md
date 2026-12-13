---
name: zsh-completion
description: >
  Write Zsh completion scripts using the modern compsys framework. Use this skill whenever asked to
  create, write, fix, debug, or improve a Zsh completion function (_arguments, compdef, #compdef,
  tab completion). Also trigger when seeing zsh autocompletion, shell completion scripts, _compdef tags,
  or requests involving command-line tab completion for any CLI tool. Even if the user just says
  "add completions for X" or "make tab completion work", this skill applies.
---

Write a Zsh completion script for the specified command. $ARGUMENTS

# Zsh Completion Skill

This skill produces high-quality Zsh completion scripts using the modern compsys framework.
Never use the legacy `compctl` system.

## Research Phase

Before writing any completion code, understand the command's full interface:

1. Pick the source of truth for the interface:
   - **The request gives a URL of the command's source code (or a local source checkout):**
     read that source. It is the authority for options, subcommands, hidden flags, and the
     type of each option's argument.
   - **The request gives no source code URL:** load the `reverse-engineer-anything` skill with
     the Skill tool and recover the interface from the installed binary or package. Resolve
     the target with `whence -p <cmd>` (or `command -v <cmd>`), then follow that skill's own
     target routing. Extract the option and subcommand tree, which options take arguments
     and of what kind (file, directory, fixed choice list, free text), hidden or undocumented
     flags, and any built-in completion generator (e.g. a `completion zsh` subcommand).
     - If the command is not installed, REA has nothing to analyse: ask the user for the
       source code URL or the binary instead of guessing.
     - If REA is unavailable or fails, fall back to `--help` and the man page, and state in
       your reply that the interface was taken from help text only.

   In both cases, read `--help` output and the man page as a cheap cross-check; where they
   disagree with the source or the binary, trust the source or the binary.
2. Identify the option style: GNU long opts, POSIX short, subcommands, flags-only, mixed
3. Map out subcommand trees if they exist
4. Note which options take arguments and what types (files, dirs, choices, etc.)
5. Check for dynamic completions (e.g., `docker ps` for container names)

For authoritative reference on compsys internals, read:
- Builtin commands (compadd, compset): `references/compsys-builtins.md`
- Utility functions (_arguments, _describe, etc.): `references/utility-functions.md`
- Zsh HTML docs: `/opt/homebrew/share/zsh/htmldoc/Completion-System.html`
- Real-world examples: `/opt/homebrew/share/zsh/functions/` (look at `_git`, `_docker`, `_ssh`)

## Structure Decision

Choose the right structure based on command complexity:

| Command Style | Structure | Example |
|---|---|---|
| Simple flags only | Flat `_arguments` | `_ls` |
| Flags + subcommands | `_arguments -C` + state machine | `_git` |
| Keyword/value lists | `_values` | feature flags |
| Multiple tag sources | `_alternative` | user@host |
| Regex-based grammar | `_regex_arguments` | complex DSLs |

## Standard Template

```zsh
#compdef mycmd

_mycmd() {
  local curcontext="$curcontext" state line ret=1
  typeset -A opt_args

  _arguments -C -S -s \
    '(- :)'{-h,--help}'[show help]' \
    '(- :)'{-V,--version}'[show version]' \
    '(-v --verbose)'{-v,--verbose}'[verbose output]' \
    '(-o --output)'{-o,--output}'[output file]:file:_files' \
    '1:command:->commands' \
    '*::arg:->args' && ret=0

  case $state in
    commands)
      local -a commands=(
        'init:initialize project'
        'build:build project'
        'test:run tests'
      )
      _describe 'command' commands && ret=0
      ;;
    args)
      curcontext="${curcontext%:*:*}:mycmd-$line[1]:"
      case $line[1] in
        init)  _mycmd_init ;;
        build) _mycmd_build ;;
        test)  _mycmd_test ;;
      esac
      ;;
  esac
  return ret
}

_mycmd "$@"
```

## _arguments Quick Reference

### Flags to _arguments

| Flag | Effect |
|------|--------|
| `-s` | Enable single-letter option stacking: `-abc` = `-a -b -c` |
| `-S` | Stop completing options after `--` |
| `-C` | Modify `curcontext` for `->state` actions |
| `-w` | With `-s`, allow stacking even when options take arguments |
| `-W` | Extends `-w`: complete options after inline args |
| `-A pat` | No options after first non-option matching `pat` (e.g. `-A "-*"`) |
| `-n` | Set `NORMARG` to position of first normal argument |
| `-0` | Use NUL separator in `opt_args` values instead of colon |

### Option Spec Forms

```
-x          arg in next word
-x-         arg must be in same word: -xARG
-x+         arg in same word or next: -xARG or -x ARG
-x=         arg after = or next word: -x=ARG or -x ARG
-x=-        arg must follow =: -x=ARG only
*-x         option may be repeated
-+x / +-x   both -x and +x are valid
```

### Exclusion Lists (parenthesized prefix)

```zsh
'(-b -c)-a[desc]'                          # -a excludes -b, -c
'(-v --verbose)'{-v,--verbose}'[verbose]'  # short/long mutual (brace expansion)
'(- :)'{-h,--help}'[help]'                # - = no options, : = no args, * = no rest-args
'(group2)-a[desc]'                        # exclude entire option group
```

### Argument Specs

```
n:message:action       nth positional (required)
n::message:action      nth positional (optional)
:message:action        next positional (required)
::message:action       next positional (optional)
*:message:action       all remaining
*::message:action      remaining (words/CURRENT = non-option args only)
*:::message:action     remaining (words/CURRENT = this spec's args only)
```

### Actions

| Action | Description |
|--------|-------------|
| `(item1 item2)` | Complete from list |
| `((item1\:desc1 item2\:desc2))` | List with descriptions |
| `->state` | Set `$state`, handle in case block |
| `_files` | All files |
| `_files -/` | Directories only |
| `_files -g '*.go'` | Files matching glob |
| `{eval-string}` | Eval shell code to generate matches |
| ` ` (space) | Message only, no completions |
| `func arg...` | Call function (compadd opts auto-inserted) |
| `=action` | Insert dummy word, then do action (for nested _arguments) |

### Option Groups (mutually exclusive)

```zsh
_arguments \
  + '(operation)' \
    {-c,--compress}'[compress]' \
    {-d,--decompress}'[decompress]'
```

Options in `(name)` group are mutually exclusive. Access: `$opt_args[operation--c]`.

### Argument Sets (mutually exclusive modes)

```zsh
_arguments \
  -a \
  - set1 -c ':arg:(x y)' \
  - set2 -d ':arg:(a b)'
```

### Auto-generate from --help

```zsh
_arguments -- \
  '*=FILE*:file:_files' \
  '*=DIR*:directory:_files -/' \
  '*\*:toggle:(yes no)'
```

## Key Utility Functions

### _describe -- items with descriptions
```zsh
local -a items=('opt1:description one' 'opt2:description two')
_describe 'thing' items
```

### _alternative -- multiple tag sources
```zsh
_alternative \
  'users:user:_users' \
  'hosts:host:_hosts' \
  'files:file:_files'
```

### _values -- keyword/flag completion (optionally separated)
```zsh
_values -s , 'feature' \
  'debug[enable debug]' \
  'verbose[verbose output]' \
  'color[colors]::when:(auto always never)'
```

### _files -- file/directory completion
```zsh
_files                        # all files
_files -/                     # directories only
_files -g '*.{js,ts}'         # glob pattern
_files -W $dir                # relative to $dir
```

### _pick_variant -- handle command variants (GNU vs BSD)
```zsh
local variant
_pick_variant -r variant gnu='(GNU|uutils)' bsd unix --version
case $variant in
  gnu) args+=('(-v --verbose)'{-v,--verbose}'[verbose]') ;;
  *)   args=( ${${${args:#(|*\))--*}//--[^ )]#/}/\( #\)/} ) ;;  # strip long opts
esac
```

### _sequence -- separated lists
```zsh
_sequence -s : _files -/   # colon-separated dirs (like PATH)
```

### _multi_parts -- path-like segment completion
```zsh
local -a pkgs=(com.example.foo com.example.bar)
_multi_parts . pkgs   # completes each dot-segment individually
```

### _sep_parts -- multi-segment with separator
```zsh
_sep_parts '(alice bob)' @ '(host1 host2)'
```

### _guard -- conditional display
```zsh
_arguments '-n-: :_guard "[0-9]#" "numeric value"'
```

### _message -- help text without matches
```zsh
_message 'enter a URL'
```

### _call_program -- run external command (user-overridable via zstyle)
```zsh
local -a output=( ${(f)"$(_call_program targets make -qp 2>/dev/null)"} )
```

### _gnu_generic -- quick completion from --help
```zsh
compdef _gnu_generic mycommand
```

### Caching
```zsh
local cache_id="mycmd_completions"
if _cache_invalid $cache_id || ! _retrieve_cache $cache_id; then
  local -a completions=( $(expensive_command) )
  _store_cache $cache_id completions
fi
compadd -a completions
```

## Common Patterns

### Subcommand Dispatch
```zsh
_mycmd() {
  local curcontext="$curcontext" state line ret=1
  typeset -A opt_args

  _arguments -C \
    '(- :)'{-h,--help}'[help]' \
    '(-v --verbose)'{-v,--verbose}'[verbose]' \
    '1:command:->commands' \
    '*::arg:->args' && ret=0

  case $state in
    commands)
      local -a commands=(
        'start:start service'
        'stop:stop service'
        'status:show status'
      )
      _describe 'command' commands && ret=0
      ;;
    args)
      curcontext="${curcontext%:*:*}:mycmd-$line[1]:"
      case $line[1] in
        start)
          _arguments \
            '(-d --daemon)'{-d,--daemon}'[daemonize]' \
            '(-p --port)'{-p,--port}'[port]:port:' && ret=0 ;;
        stop)
          _arguments '(-f --force)'{-f,--force}'[force]' && ret=0 ;;
        status)
          _arguments '(-j --json)'{-j,--json}'[JSON output]' && ret=0 ;;
      esac ;;
  esac
  return ret
}
```

### Dynamic Completion from Command Output
```zsh
_mycmd_targets() {
  local -a targets
  targets=( ${(f)"$(mycmd list-targets 2>/dev/null)"} )
  _describe 'target' targets
}
```

### Completion from Config File
```zsh
_mycmd_profiles() {
  local config="${XDG_CONFIG_HOME:-$HOME/.config}/mycmd/config.yaml"
  [[ -f $config ]] || return 1
  local -a profiles=( ${(f)"$(grep '^[a-zA-Z]' $config | sed 's/:.*//')"} )
  _describe 'profile' profiles
}
```

### Brace Expansion for Short/Long Options
```zsh
'(-q --quiet -v --verbose)'{-q,--quiet}'[quiet]'
'(-q --quiet -v --verbose)'{-v,--verbose}'[verbose]'
```

### Repeatable Options
```zsh
'*'{-I,--include}'[include path]:dir:_files -/'
'*'{-D,--define}'[define]:macro:'
```

### Inline Value (no space)
```zsh
'-O-[optimization]:level:(0 1 2 3 s z)'    # -O2
'-O+[optimization]:level:(0 1 2 3 s z)'    # -O2 or -O 2
```

### Nested Subcommands
```zsh
# Inside args handler:
case $line[1] in
  remote)
    _arguments -C \
      '1:remote cmd:->remote_cmds' \
      '*::remote arg:->remote_args' && ret=0
    case $state in
      remote_cmds)
        _describe 'remote command' '(add:add remove:remove list:list)' && ret=0 ;;
      remote_args)
        case $line[1] in
          add) _arguments ':name:' ':url:' && ret=0 ;;
        esac ;;
    esac ;;
esac
```

## Low-Level: compadd

```zsh
compadd -X 'header' -d descs -a matches
compadd -P 'prefix' -S 'suffix' -q -- items
compadd -f -W $dir -- $files
```

Key flags: `-P`/`-S` prefix/suffix, `-d` display array, `-X` explanation, `-f` filenames, `-q` auto-remove suffix, `-J` sorted group, `-V` unsorted group, `-M` matchspec, `-F` filter, `-W` dir prefix, `-U` use regardless of word, `-l` one per line, `-o` ordering, `-E` empty matches for layout, `-n` add but don't list.

For the full compadd/compset reference, read `references/compsys-builtins.md`.

## compset -- Modify PREFIX/SUFFIX

```zsh
compset -P '*='      # strip prefix through '='
compset -P 'prefix'  # strip literal prefix
compset -S ':*'      # strip suffix from ':'
compset -q           # handle quoted words
compset -n 2         # remove first word from $words, adjust $CURRENT
compset -N '|'       # narrow words to after last '|'
```

## Special Parameters

- `$words` -- array of command line words
- `$CURRENT` -- index of current word
- `$PREFIX` / `$SUFFIX` -- text before/after cursor in current word
- `$IPREFIX` / `$ISUFFIX` -- ignored prefix/suffix (not part of match)
- `$compstate[context]` -- completion context type
- `$compstate[insert]` -- insertion mode
- `$compstate[nmatches]` -- matches added so far

## Testing & Debugging

```zsh
unfunction _mycmd; autoload -U _mycmd   # reload
# Ctrl-x h  -- show contexts and tags
# Ctrl-x ?  -- trace completion execution
source ./_mycmd                         # source directly
```

## Installation

File must be named `_commandname`, start with `#compdef commandname`, and live in `$fpath`:

```zsh
# In .zshrc before compinit:
fpath=(/path/to/completions $fpath)
autoload -U compinit && compinit
```

## Critical Rules

1. First line: `#compdef cmdname`
2. File name: `_cmdname` (underscore prefix)
3. Escape literal colons in specs: `\:`
4. Use brace expansion for short/long pairs: `'(-v --verbose)'{-v,--verbose}'[desc]'`
5. Declare `local curcontext state line ret=1` and `typeset -A opt_args` when using `->state`
6. Return `ret` (0 = matches added)
7. Prefer `_files` over `_path_files`
8. Use `_call_program` for external commands (user-overridable)
9. Wrap: `_mycmd() { ... }; _mycmd "$@"` for proper scoping
10. Test with actual Tab completion, not just syntax
