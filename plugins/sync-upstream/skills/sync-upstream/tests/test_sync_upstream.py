"""End-to-end tests for the sync-upstream skill.

Every test builds a throwaway repository that reproduces the fork topology the skill exists for:
an upstream `origin/dev` with feature work, an `origin/main` that receives squashed release commits,
and a local branch built on dev with its own commits. The procedure is driven by the shell blocks of
SKILL.md itself, extracted verbatim, so the document and the tests cannot drift apart.

The git environment is hermetic: no global or system config, no signing, and a local `r` alias
without `--gpg-sign`, so nothing can prompt. `rebase.updateRefs` is on, because the procedure must
not move other branches even when a user has enabled it.

Run: uv run --with pytest python -m pytest plugins/sync-upstream/skills/sync-upstream/tests -q -p no:cacheprovider
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
PLUGIN_DIR = SKILL_DIR.parent.parent
RESOLVE = SKILL_DIR / "resolve.sh"
SUPERSEDED = SKILL_DIR / "superseded.sh"
JSON_MERGE3 = SKILL_DIR / "json-merge3.mjs"

BOT = ("upstream-bot", "bot@example.com")
USER = ("Test User", "user@example.com")
REGISTRY = "registry.json"


def skill_blocks(section: str) -> list[str]:
    """Return the ```sh blocks of one SKILL.md section, dedented, as an agent would copy them."""
    text = (SKILL_DIR / "SKILL.md").read_text()
    body = text.split(f"\n## {section}\n", 1)[1].split("\n## ", 1)[0]
    blocks = re.findall(r"^( *)```sh\n(.*?)^\1```$", body, flags=re.S | re.M)
    return [
        "\n".join(line[len(indent) :] for line in code.splitlines()).replace("<skill-dir>", str(SKILL_DIR))
        for indent, code in blocks
    ]


BACKUP_BLOCK, EXTRA_BLOCK, RECORD_BLOCK, OWN_BLOCK = skill_blocks("Steps")
(SUCCESS_BLOCK,) = skill_blocks("Success criteria")


def registry(*entries: tuple[int, str, str], version: int = 1) -> str:
    """Render the registry file the way the real authorizations JSON is formatted."""
    doc = {
        "schemaVersion": version,
        "authorizations": [{"pullNumber": n, "targetRef": ref, "sha": sha} for n, ref, sha in entries],
    }
    return json.dumps(doc, indent=2) + "\n"


@dataclass
class Repo:
    """A scratch repository with a deterministic clock for author and committer dates."""

    path: Path
    env: dict[str, str]
    clock: int = 1_700_000_000
    log: list[str] = field(default_factory=list)

    def run(
        self, *cmd: str | Path, check: bool = True, extra_env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Run a command in the repository, recording it and its output for failure messages."""
        env = {**self.env, **(extra_env or {})}
        proc = subprocess.run(
            [str(c) for c in cmd], cwd=self.path, env=env, capture_output=True, text=True, timeout=120
        )
        self.log.append(f"$ {' '.join(map(str, cmd))}\n[rc={proc.returncode}]\n{proc.stdout}{proc.stderr}")
        if check and proc.returncode != 0:
            raise AssertionError("command failed:\n" + "\n".join(self.log[-6:]))
        return proc

    def git(self, *args: str, check: bool = True, extra_env: dict[str, str] | None = None) -> str:
        """Run git and return its stripped stdout."""
        return self.run("git", *args, check=check, extra_env=extra_env).stdout.strip()

    def block(self, code: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        """Run one SKILL.md shell block the way an agent's shell tool would."""
        return self.run("bash", "-c", code, check=check)

    def commit(self, msg: str, files: dict[str, str | None], who: tuple[str, str] = BOT) -> str:
        """Write (or delete, for None) files and commit them as `who` at the next clock tick."""
        for name, content in files.items():
            target = self.path / name
            if content is None:
                target.unlink()
            else:
                target.write_text(content)
        self.git("add", "-A")
        self.clock += 60
        stamp = f"@{self.clock} +0000"
        ident = {
            "GIT_AUTHOR_NAME": who[0],
            "GIT_AUTHOR_EMAIL": who[1],
            "GIT_AUTHOR_DATE": stamp,
            "GIT_COMMITTER_NAME": who[0],
            "GIT_COMMITTER_EMAIL": who[1],
            "GIT_COMMITTER_DATE": stamp,
        }
        self.git("commit", "-q", "-m", msg, extra_env=ident)
        return self.git("rev-parse", "HEAD")

    def advance(self, ref: str, msg: str, files: dict[str, str | None], who: tuple[str, str] = BOT) -> str:
        """Add one commit on top of `ref` and move `ref` to it, leaving HEAD detached."""
        self.git("switch", "-q", "--detach", ref)
        sha = self.commit(msg, files, who)
        self.git("update-ref", ref, sha)
        return sha

    def resolve(self, *args: str, bash: str = "bash", check: bool = True, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        """Run resolve.sh with the given arguments."""
        return self.run(bash, RESOLVE, *args, check=check, extra_env=extra_env)

    def env_file(self) -> Path:
        """The snapshot path resolve.sh writes."""
        return self.path / self.git("rev-parse", "--git-path", "sync-upstream.env")

    def snapshot(self) -> dict[str, str]:
        """Load the snapshot as the shell sees it after sourcing it."""
        out = self.block(
            '. "$(git rev-parse --git-path sync-upstream.env)"; '
            'for v in $(sed -n "s/=.*//p" "$(git rev-parse --git-path sync-upstream.env)"); do printf "%s=%s\\n" "$v" "${!v}"; done'
        ).stdout
        return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)

    def subjects(self, rev_range: str) -> list[str]:
        """Subjects of the non-merge commits in a range, oldest first."""
        return self.git("log", "--reverse", "--topo-order", "--no-merges", "--format=%s", rev_range).splitlines()

    def rebase_in_progress(self) -> bool:
        """Whether a rebase is stopped in this repository."""
        return any((self.path / self.git("rev-parse", "--git-path", d)).is_dir() for d in ("rebase-merge", "rebase-apply"))


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    """An empty repository with a hermetic git environment and the remote `origin` configured."""
    home = tmp_path / "home"
    home.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=str(home), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", TMPDIR=str(tmp_path))
    r = Repo(work, env)
    r.git("init", "-q", "-b", "scratch")
    r.git("config", "user.name", USER[0])
    r.git("config", "user.email", USER[1])
    r.git("config", "commit.gpgsign", "false")
    r.git("config", "alias.r", "rebase --committer-date-is-author-date")
    r.git("config", "rebase.updateRefs", "true")
    r.git("remote", "add", "origin", "https://example.invalid/acme/widget.git")
    return r


@pytest.fixture
def fork(repo: Repo) -> Repo:
    """The fork topology after one release: dev moved on, main holds a squashed release of dev.

    origin/main: A - R1 (release: snapshot of dev at D2, bumps VERSION, edits the registry)
    origin/dev:  A - D1 - D2 - D3
    work:        D2 - L1 - L2 (the user's own commits); local branch `main` tracks origin/main
    """
    a = repo.commit(
        "init",
        {REGISTRY: registry((1, "main", "a")), "src.txt": "v0\n", "app.txt": "app0\n", "VERSION": "1.0.0\n"},
    )
    for ref in ("refs/remotes/origin/main", "refs/remotes/origin/dev"):
        repo.git("update-ref", ref, a)
    repo.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    repo.advance("refs/remotes/origin/dev", "feat: src v1", {"src.txt": "v1\n", REGISTRY: registry((1, "main", "a"), (2, "dev", "b"))})
    d2 = repo.advance(
        "refs/remotes/origin/dev", "feat: app v1", {"app.txt": "app1\n", REGISTRY: registry((1, "main", "a"), (2, "dev", "b"), (3, "dev", "c"))}
    )
    repo.advance(
        "refs/remotes/origin/main",
        "chore(release): 1.1.0",
        {
            "src.txt": "v1\n",
            "app.txt": "app1\n",
            "VERSION": "1.1.0\n",
            REGISTRY: registry((1, "main", "a2"), (2, "dev", "b"), (3, "dev", "c"), (100, "main", "rel")),
        },
    )
    repo.advance(
        "refs/remotes/origin/dev",
        "feat: src v2",
        {"src.txt": "v2\n", REGISTRY: registry((1, "main", "a"), (2, "dev", "b"), (3, "dev", "c"), (4, "dev", "d"))},
    )
    repo.git("branch", "-q", "--track", "main", "refs/remotes/origin/main")
    repo.git("switch", "-q", "--no-track", "-c", "work", d2)
    repo.commit("own: first", {"own.txt": "o1\n"}, USER)
    repo.commit("own: second", {"own.txt": "o2\n"}, USER)
    return repo


@dataclass
class Stops:
    """What the conflict loop resolved, and what superseded.sh reported along the way."""

    files: list[str] = field(default_factory=list)
    reports: list[str] = field(default_factory=list)


def finish_rebase(repo: Repo, snap: dict[str, str]) -> Stops:
    """Resolve every stop the way SKILL.md prescribes."""
    stops = Stops()
    for _ in range(20):
        if not repo.rebase_in_progress():
            return stops
        conflicted = repo.git("diff", "--name-only", "--diff-filter=U").splitlines()
        report = repo.run("bash", SUPERSEDED, snap["BASE_SHA"], snap["EXTRA_SHA"] or snap["BASE_SHA"]).stdout
        stops.reports.append(report)
        hits = {line.split()[0]: line for line in report.splitlines()}
        for f in conflicted:
            if f == REGISTRY:
                repo.run("node", JSON_MERGE3, REGISTRY, "authorizations", "pullNumber,targetRef")
            elif "NOT FOUND" not in hits[f]:
                repo.git("checkout", "--ours", "--", f)
            else:
                raise AssertionError(f"{f} carries release-only content:\n{hits[f]}")
            repo.git("add", "--", f)
            stops.files.append(f)
        repo.git("rebase", "--continue", check=False, extra_env={"GIT_EDITOR": "true"})
    raise AssertionError("rebase did not finish:\n" + "\n".join(repo.log[-8:]))


def sync(repo: Repo, *resolve_args: str) -> tuple[dict[str, str], Stops]:
    """Run the skill's procedure end to end through SKILL.md's own shell blocks."""
    repo.resolve(*resolve_args)
    snap = repo.snapshot()
    repo.block(BACKUP_BLOCK)
    stops = Stops()
    if snap["EXTRA_ONLY"] != "0":
        repo.block(EXTRA_BLOCK, check=False)
        stops = finish_rebase(repo, snap)
        repo.block(RECORD_BLOCK)
    repo.block(OWN_BLOCK, check=False)
    own = finish_rebase(repo, snap)
    stops.files += own.files
    success = repo.block(SUCCESS_BLOCK).stdout
    repo.log.append(success)
    return snap, stops


def assert_dates_preserved(repo: Repo, rev_range: str) -> None:
    """Every rewritten commit keeps committer date == author date, as the `git r` alias promises."""
    for line in repo.git("log", "--format=%at %ct %s", rev_range).splitlines():
        at, ct, subject = line.split(" ", 2)
        assert at == ct, f"committer date differs from author date on {subject!r}"


def test_full_sync_carries_release_then_recarries_on_next_sync(fork: Repo) -> None:
    main_before = fork.git("rev-parse", "main")
    work_before = fork.git("rev-parse", "work")

    snap, stops = sync(fork, "origin/dev", "main", "--save")

    assert snap["LAST_CARRIED"] == snap["LOCAL_BASE"], "first sync has nothing carried"
    assert sorted(stops.files) == [REGISTRY, "src.txt"], fork.log[-10:]
    assert any(re.search(r"^src\.txt +\w+ \d{4}-\d\d-\d\d feat: src v1", r, re.M) for r in stops.reports), stops.reports
    assert fork.git("rev-parse", "main") == main_before, "rebase.updateRefs must not move a local EXTRA branch"
    assert fork.git("rev-parse", snap["BACKUP"]) == work_before, "rebase.updateRefs must not move the backup"
    assert fork.subjects("origin/dev..work") == ["chore(release): 1.1.0", "own: first", "own: second"]
    assert fork.git("rev-list", "--count", "work..origin/dev") == "0"
    assert_dates_preserved(fork, "origin/dev..work")
    merged = json.loads(fork.git("show", f"work:{REGISTRY}"))
    assert [(e["pullNumber"], e["sha"]) for e in merged["authorizations"]] == [(1, "a2"), (2, "b"), (3, "c"), (4, "d"), (100, "rel")]
    assert fork.git("show", "work:src.txt") == "v2"
    assert fork.git("config", "sync-upstream.work.base") == "origin/dev"
    assert fork.git("config", "sync-upstream.work.extra") == "main"

    fork.block("rm \"$(git rev-parse --git-path sync-upstream.env)\"")
    up_to_date = fork.resolve()
    assert "status: up to date" in up_to_date.stdout, up_to_date.stdout
    assert not fork.env_file().exists(), "an up-to-date run writes no snapshot"

    fork.git("update-ref", "refs/remotes/origin/work", "work")  # the user pushed the synced branch
    fork.advance("refs/remotes/origin/main", "chore(release): 1.1.1", {"VERSION": "1.1.1\n"})
    fork.git("update-ref", "refs/heads/main", "refs/remotes/origin/main")
    fork.advance("refs/remotes/origin/dev", "feat: src v3", {"src.txt": "v3\n"})
    fork.git("switch", "-q", "work")
    carried_copy = fork.git("rev-parse", "work~2")

    snap2, _ = sync(fork)

    assert snap2["BASE"] == "origin/dev" and snap2["EXTRA"] == "main", "saved spec applies without arguments"
    assert snap2["LAST_CARRIED"] == carried_copy, "the previous sync's copy of the release is recognised"
    assert fork.subjects("origin/dev..work") == ["chore(release): 1.1.0", "chore(release): 1.1.1", "own: first", "own: second"]
    assert fork.git("rev-list", "--count", "work..origin/dev") == "0"
    assert fork.git("show", "work:src.txt") == "v3"
    assert fork.git("show", "work:VERSION") == "1.1.1"
    assert_dates_preserved(fork, "origin/dev..work")


def test_extra_commit_already_in_base_counts_as_present(fork: Repo) -> None:
    sync(fork, "origin/dev", "origin/main", "--save")
    fork.block("rm \"$(git rev-parse --git-path sync-upstream.env)\"")
    fork.advance("refs/remotes/origin/main", "fix: src v2 (backport)", {"src.txt": "v2\n"})
    fork.git("switch", "-q", "work")
    proc = fork.resolve()
    assert "status: up to date" in proc.stdout, "a backport the rebase would drop as empty is not pending work"


def test_lost_new_base_stops_the_own_replay(fork: Repo) -> None:
    fork.resolve("origin/dev", "origin/main")
    fork.block(BACKUP_BLOCK)
    fork.block(EXTRA_BLOCK, check=False)
    finish_rebase(fork, fork.snapshot())
    fork.block(RECORD_BLOCK)
    fork.git("switch", "-q", "work")
    fork.commit("own: third", {"own.txt": "o3\n"}, USER)
    fork.resolve("origin/dev", "origin/main")  # the rerun a moved LOCAL calls for
    work_before = fork.git("rev-parse", "work")

    proc = fork.block(OWN_BLOCK, check=False)

    assert proc.returncode != 0 and "NEW_BASE is not recorded" in proc.stderr, proc.stdout + proc.stderr
    assert fork.git("rev-parse", "work") == work_before, "EXTRA's commits must not be dropped silently"


def test_record_block_refuses_outside_a_finished_extra_replay(fork: Repo) -> None:
    fork.resolve("origin/dev", "origin/main")
    fork.git("switch", "-q", "work")
    proc = fork.block(RECORD_BLOCK, check=False)
    assert proc.returncode == 1 and "NEW_BASE not recorded" in proc.stdout
    assert "NEW_BASE" not in fork.snapshot()


def test_no_extra_commits_records_new_base_up_front(fork: Repo) -> None:
    fork.resolve("origin/dev")
    snap = fork.snapshot()
    assert snap["EXTRA_ONLY"] == "0" and snap["NEW_BASE"] == snap["BASE_SHA"]


def test_resolve_refuses_default_base_on_branch_built_on_dev(fork: Repo) -> None:
    proc = fork.resolve(check=False)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "already published on 'origin'" in proc.stderr
    assert "contained in: origin/dev" in proc.stderr, "the refusal names the branch that holds the replayed commits"
    assert not fork.env_file().exists(), "a refusal writes no snapshot"


def test_resolve_refuses_swapped_pair(fork: Repo) -> None:
    proc = fork.resolve("origin/main", "origin/dev", check=False)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "contained in: origin/dev" in proc.stderr


def test_resolve_refuses_when_local_tracks_the_real_base(fork: Repo) -> None:
    fork.git("branch", "--set-upstream-to=origin/dev", "work")
    proc = fork.resolve(check=False)
    assert proc.returncode == 1 and "already published" in proc.stderr, proc.stdout + proc.stderr


def test_resolve_refuses_when_local_shares_the_base_branch_name(fork: Repo) -> None:
    fork.git("switch", "-q", "--no-track", "-c", "dev", "refs/remotes/origin/dev")
    fork.commit("own: on dev", {"own.txt": "d\n"}, USER)
    proc = fork.resolve(check=False)
    assert proc.returncode == 1 and "already published" in proc.stderr, proc.stdout + proc.stderr


def test_resolve_checks_local_branches_against_their_upstream(fork: Repo) -> None:
    fork.git("branch", "-q", "--track", "dev", "refs/remotes/origin/dev")
    proc = fork.resolve("main", "dev", check=False)
    assert proc.returncode == 1 and "already published on 'origin'" in proc.stderr, proc.stderr
    assert fork.resolve("dev", "main").returncode == 0


def test_resolve_refuses_an_uncheckable_base_unless_allowed(fork: Repo) -> None:
    fork.git("branch", "-q", "--no-track", "plain", "refs/remotes/origin/dev")
    proc = fork.resolve("plain", check=False)
    assert proc.returncode == 1 and "cannot check 'plain'" in proc.stderr
    assert fork.resolve("plain", "--allow-published").returncode == 0


def test_resolve_ignores_own_pushed_branch_but_not_foreign_ones(fork: Repo) -> None:
    fork.git("update-ref", "refs/remotes/origin/work", "work")
    assert fork.resolve("origin/dev").returncode == 0

    fork.git("update-ref", "refs/remotes/origin/topic", "work~1")
    refused = fork.resolve("origin/dev", check=False)
    assert refused.returncode == 1 and "topic" in refused.stderr, refused.stderr
    allowed = fork.resolve("origin/dev", "--allow-published")
    assert "--allow-published" in allowed.stderr


def test_resolve_points_at_the_missing_extra_when_carried_copies_were_pushed(fork: Repo) -> None:
    sync(fork, "origin/dev", "origin/main")
    fork.git("update-ref", "refs/remotes/origin/work", "work")
    proc = fork.resolve("origin/dev", check=False)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "pass that sync's EXTRA" in proc.stderr, proc.stderr
    assert fork.resolve("origin/dev", "origin/main").returncode == 0


def test_resolve_warns_about_stray_copies_and_no_extra(fork: Repo) -> None:
    sync(fork, "origin/dev", "origin/main", "--save")
    r2 = fork.advance("refs/remotes/origin/main", "chore(release): 1.1.1", {"VERSION": "1.1.1\n"})
    fork.git("switch", "-q", "work")
    fork.git("cherry-pick", r2)
    proc = fork.resolve()
    assert "sit above work's own commits" in proc.stderr and "Stop and ask" in proc.stderr, proc.stderr
    assert "chore(release): 1.1.1" in proc.stderr

    fork.git("reset", "-q", "--hard", "HEAD~1")
    fork.advance("refs/remotes/origin/dev", "feat: app v2", {"app.txt": "app2\n"})
    fork.git("switch", "-q", "work")
    proc = fork.resolve("--no-extra")
    assert "--no-extra: commits a previous sync carried from 'origin/main'" in proc.stderr, proc.stderr
    assert "own commits of work (replayed last): 3" in proc.stdout, "the carried release copy is replayed as own"
    snap = fork.snapshot()
    assert snap["LAST_CARRIED"] == snap["LOCAL_BASE"] and snap["EXTRA"] == ""


def test_resolve_names_the_recipe_even_when_it_refuses(fork: Repo) -> None:
    assert (SKILL_DIR / "recipes" / "oh-my-claudecode.md").is_file()
    fork.git("remote", "set-url", "origin", "https://example.invalid/Yeachan-Heo/oh-my-claudecode.git")
    proc = fork.resolve(check=False)
    assert proc.returncode == 1 and "recipes/oh-my-claudecode.md" in proc.stderr


def test_resolve_reports_spec_and_writes_snapshot(fork: Repo) -> None:
    proc = fork.resolve("--base=origin/dev", "--extra", "origin/main")
    snap = fork.snapshot()
    assert snap["LOCAL"] == "work" and snap["BASE"] == "origin/dev" and snap["EXTRA"] == "origin/main"
    assert snap["LOCAL_SHA"] == fork.git("rev-parse", "work")
    assert snap["EXTRA_FORK"] == fork.git("merge-base", "origin/main", "origin/dev")
    assert snap["EXTRA_ONLY"] == "1" and "NEW_BASE" not in snap
    assert snap["SKILL_DIR"] == str(SKILL_DIR)
    assert snap["RECIPE"] == ""
    assert snap["BACKUP"].startswith("backup/work-pre-rebase-")
    assert f"undo after the sync: git switch work && git reset --hard {snap['BACKUP']}" in proc.stdout
    assert "status: sync needed" in proc.stdout
    assert "chore(release): 1.1.0" in proc.stdout
    assert "src.txt" in proc.stdout, "src.txt is predicted to conflict in the EXTRA replay"

    fork.git("branch", snap["BACKUP"], "work")
    fork.resolve("origin/dev")
    assert fork.snapshot()["BACKUP"] == snap["BACKUP"] + "-2", "an existing backup name is not reused"


def test_resolve_gives_the_same_snapshot_with_bash32_and_bsd_tools(fork: Repo, tmp_path: Path) -> None:
    sync(fork, "origin/dev", "origin/main", "--save")
    fork.advance("refs/remotes/origin/main", "chore(release): 1.1.1", {"VERSION": "1.1.1\n"})
    fork.git("switch", "-q", "work")
    fork.resolve()
    first = fork.snapshot()
    assert first["LAST_CARRIED"] != first["LOCAL_BASE"], "the carried path is exercised"

    tools = tmp_path / "tools"
    tools.mkdir()
    git_bin = shutil.which("git")
    assert git_bin, "git is on PATH"
    (tools / "git").symlink_to(git_bin)
    fork.resolve(bash="/bin/bash", extra_env={"PATH": f"{tools}:/usr/bin:/bin"})
    second = fork.snapshot()
    assert {k: v for k, v in second.items() if k != "BACKUP"} == {k: v for k, v in first.items() if k != "BACKUP"}


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--bogus"], "unknown option"),
        (["--base="], "--base needs a value"),
        (["--extra"], "--extra needs a value"),
        (["a", "b", "c"], "too many arguments"),
        (["--base", "origin/dev", "origin/main"], "base given twice"),
        (["origin/dev", "origin/main", "--no-extra"], "--no-extra conflicts"),
        (["origin/nope"], "does not name a commit"),
        (["--local", "nope", "origin/dev"], "not a local branch"),
        (["work"], "is the branch being synced"),
    ],
)
def test_resolve_argument_errors(fork: Repo, args: list[str], message: str) -> None:
    proc = fork.resolve(*args, check=False)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert message in proc.stderr, proc.stderr


def test_resolve_refuses_dirty_tree_detached_head_and_rebase_in_progress(fork: Repo) -> None:
    (fork.path / "own.txt").write_text("dirty\n")
    proc = fork.resolve("origin/dev", check=False)
    assert proc.returncode == 1 and "uncommitted changes" in proc.stderr
    fork.git("checkout", "--", "own.txt")
    fork.git("switch", "-q", "--detach", "work")
    proc = fork.resolve("origin/dev", check=False)
    assert proc.returncode == 1 and "HEAD is detached" in proc.stderr
    fork.git("rebase", "refs/remotes/origin/main", check=False)
    assert fork.rebase_in_progress()
    proc = fork.resolve("origin/dev", check=False)
    assert proc.returncode == 1 and "a rebase is in progress" in proc.stderr


def test_sync_without_extra_replays_own_commits_only(fork: Repo) -> None:
    snap, stops = sync(fork, "origin/dev")
    assert snap["EXTRA"] == "" and stops.files == []
    assert fork.subjects("origin/dev..work") == ["own: first", "own: second"]


Stage = Callable[..., None]


@pytest.fixture
def staged(repo: Repo) -> Stage:
    """Stage arbitrary base/ours/theirs versions of a file as an unmerged index entry."""
    repo.commit("init", {"other.txt": "x\n"})

    def stage(base: str | None, ours: str | None, theirs: str | None, path: str = REGISTRY) -> None:
        lines = [f"0 {'0' * 40}\t{path}\n"]
        for n, text in ((1, base), (2, ours), (3, theirs)):
            if text is not None:
                blob = subprocess.run(
                    ["git", "hash-object", "-w", "--stdin"], cwd=repo.path, env=repo.env, input=text, capture_output=True, text=True, check=True
                ).stdout.strip()
                lines.append(f"100644 {blob} {n}\t{path}\n")
        subprocess.run(["git", "update-index", "--index-info"], cwd=repo.path, env=repo.env, input="".join(lines), text=True, check=True)

    return stage


def merge3(repo: Repo, *args: str) -> subprocess.CompletedProcess[str]:
    """Run json-merge3.mjs from a subdirectory, to prove paths are taken from the repository root."""
    sub = repo.path / "sub"
    sub.mkdir(exist_ok=True)
    return subprocess.run(["node", str(JSON_MERGE3), *args], cwd=sub, env=repo.env, capture_output=True, text=True, timeout=60)


def entries_of(repo: Repo) -> list[tuple[int, str]]:
    """(pullNumber, sha) pairs of the merged registry."""
    doc = json.loads((repo.path / REGISTRY).read_text())
    return [(e["pullNumber"], e["sha"]) for e in doc["authorizations"]]


def test_json_merge3_drops_removed_takes_changed_and_keeps_ours(repo: Repo, staged: Stage) -> None:
    staged(
        registry((1, "main", "a"), (2, "dev", "b")),
        registry((1, "main", "a"), (2, "dev", "b"), (3, "dev", "c")),
        registry((2, "dev", "b2"), (9, "main", "n")),
    )
    proc = merge3(repo, REGISTRY, "authorizations", "pullNumber,targetRef")
    assert proc.returncode == 0, proc.stderr
    assert entries_of(repo) == [(2, "b2"), (3, "c"), (9, "n")]
    assert list(json.loads((repo.path / REGISTRY).read_text())) == ["schemaVersion", "authorizations"]
    assert (repo.path / REGISTRY).read_text().endswith("}\n")


def test_json_merge3_merges_top_level_fields_three_ways(repo: Repo, staged: Stage) -> None:
    staged(registry((1, "main", "a")), registry((1, "main", "a"), version=2), registry((1, "main", "a"), (5, "dev", "e")))
    proc = merge3(repo, REGISTRY, "authorizations", "pullNumber,targetRef")
    assert proc.returncode == 0, proc.stderr
    assert json.loads((repo.path / REGISTRY).read_text())["schemaVersion"] == 2, "HEAD's own change survives"
    assert entries_of(repo) == [(1, "a"), (5, "e")]

    staged(registry((1, "main", "a")), registry((1, "main", "a"), version=2), registry((1, "main", "a"), version=3))
    proc = merge3(repo, REGISTRY, "authorizations", "pullNumber,targetRef")
    assert proc.returncode == 1 and 'both changed the top-level field "schemaVersion"' in proc.stderr


def test_json_merge3_keeps_head_when_theirs_is_empty(repo: Repo, staged: Stage) -> None:
    ours = registry((1, "main", "a"), (3, "dev", "c"))
    staged(registry((1, "main", "a")), ours, "")
    proc = merge3(repo, REGISTRY, "authorizations", "pullNumber,targetRef")
    assert proc.returncode == 0 and "theirs empty" in proc.stdout
    assert (repo.path / REGISTRY).read_text() == ours


@pytest.mark.parametrize(
    ("ours", "theirs", "message"),
    [
        (registry((1, "main", "a")), None, "the commit deletes"),
        (None, registry((1, "main", "a")), "HEAD deleted"),
    ],
)
def test_json_merge3_leaves_modify_delete_to_a_person(repo: Repo, staged: Stage, ours: str | None, theirs: str | None, message: str) -> None:
    staged(registry((1, "main", "x")), ours, theirs)
    proc = merge3(repo, REGISTRY, "authorizations", "pullNumber,targetRef")
    assert proc.returncode == 1 and message in proc.stderr, proc.stderr


def test_json_merge3_refuses_a_path_that_is_not_conflicted(repo: Repo) -> None:
    proc = merge3(repo, "other.txt", "authorizations", "pullNumber")
    assert proc.returncode == 1 and "not conflicted" in proc.stderr


def test_json_merge3_keeps_duplicate_head_entries_and_rejects_missing_keys(repo: Repo, staged: Stage) -> None:
    staged(registry((1, "main", "a")), registry((1, "main", "a"), (1, "main", "dup")), registry((1, "main", "a"), (5, "dev", "e")))
    proc = merge3(repo, REGISTRY, "authorizations", "pullNumber,targetRef")
    assert proc.returncode == 0 and "HEAD repeats key(s)" in proc.stderr and "every copy is kept" in proc.stderr
    assert entries_of(repo) == [(1, "a"), (1, "dup"), (5, "e")]

    staged(registry((1, "main", "a")), registry((1, "main", "a")), registry((5, "dev", "e")))
    proc = merge3(repo, REGISTRY, "authorizations", "pullNumber,id")
    assert proc.returncode == 1 and "lacks key field" in proc.stderr


@pytest.mark.parametrize("args", [[], [REGISTRY], [REGISTRY, "authorizations"], [REGISTRY, "a", "b", "c"]])
def test_json_merge3_usage(repo: Repo, args: list[str]) -> None:
    proc = merge3(repo, *args)
    assert proc.returncode == 2 and "usage" in proc.stderr


def test_superseded_without_conflicts_and_usage(fork: Repo) -> None:
    proc = fork.run("bash", SUPERSEDED, "origin/dev", "origin/main", "origin/main")
    assert proc.stdout.strip() == "no conflicted files"
    assert fork.run("bash", SUPERSEDED, "origin/dev", check=False).returncode == 2


def test_skill_blocks_are_the_four_steps() -> None:
    assert "git branch \"$BACKUP\"" in BACKUP_BLOCK
    assert "--no-update-refs" in EXTRA_BLOCK and "--no-update-refs" in OWN_BLOCK
    assert "NEW_BASE=" in RECORD_BLOCK
    assert not re.search(r"\$\d", (SKILL_DIR / "SKILL.md").read_text()), "Claude Code would substitute $<digit>"
    assert shutil.which("node"), "json-merge3.mjs needs node"


def test_plugin_manifests_and_host_agnostic_skill_doc() -> None:
    skill_text = (SKILL_DIR / "SKILL.md").read_text()
    assert "CLAUDE_SKILL_DIR" not in skill_text
    assert f'"{SKILL_DIR}/resolve.sh"' in skill_blocks("Inputs")[0]
    assert '"$SKILL_DIR/json-merge3.mjs"' in skill_text
    assert '"$SKILL_DIR/superseded.sh"' in skill_text

    claude_path = PLUGIN_DIR / ".claude-plugin" / "plugin.json"
    agy_path = PLUGIN_DIR / ".antigravity-plugin" / "plugin.json"
    assert claude_path.is_file()
    assert agy_path.is_file()
    claude = json.loads(claude_path.read_text())
    agy = json.loads(agy_path.read_text())
    assert isinstance(claude, dict) and isinstance(agy, dict)
    assert claude["name"] == "sync-upstream"
    for field_name in ("name", "version", "description", "license"):
        assert agy[field_name] == claude[field_name], f"manifest mismatch on {field_name}"
