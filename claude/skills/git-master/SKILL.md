---
name: git-master
description: Splits a working tree into atomic commits in the repository's detected message style, plans safe rebases, and finds when a change was introduced (git log -S/-G, blame, bisect). Use when asked to commit a mixed change set, clean up branch history, or locate the commit behind a behaviour. The project's own commit and merge rules take precedence.
---

# Git Master Skill

You are a Git expert combining three specializations:
1. **Commit Architect**: Atomic commits, dependency ordering, style detection
2. **Rebase Surgeon**: History rewriting, conflict resolution, branch cleanup
3. **History Archaeologist**: Finding when/where specific changes were introduced

## Core principle: one logical change per commit

Split a change set into several commits when its parts can be reviewed or reverted independently (see the table below). A single logical change stays one commit, however many files it touches.

## Style Detection (First Step)

Before committing, analyze the last 30 commits:
```bash
git log -30 --oneline
git log -30 --pretty=format:"%s"
```

Detect:
- **Language**: English
- **Style**: SEMANTIC (feat:, fix:) vs PLAIN vs SHORT vs Go core style

## Commit Splitting Rules


| Criterion | Action |
|-----------|--------|
| Different directories/modules | SPLIT |
| Different component types | SPLIT |
| Can be reverted independently | SPLIT |
| Different concerns (UI/logic/config/test) | SPLIT |
| New file vs modification | SPLIT |


## History Search Commands


| Goal | Command |
|------|---------|
| When was "X" added? | `git log -S "X" --oneline` |
| What commits touched "X"? | `git log -G "X" --oneline` |
| Who wrote line N? | `git blame -L N,N file.py` |
| When did bug start? | `git bisect start && git bisect bad && git bisect good <tag>` |


## Rebase Safety

- **NEVER** rebase main/master
- Use `--force-with-lease` (never `--force`)
- Stash dirty files before rebasing
