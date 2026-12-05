#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Route an engineering request to the best-matching installed skill with Jev.

Jev (TypeSafe's System One model) answers typed questions only: it ranks the skill
directory and scores the top candidates. Every decision (threshold, fallback, what
gets loaded) is made in this file. The only network call is POST /v1/systemone, and
nothing Jev returns is executed: a Choice can only name an option that was sent.

Standard library only, so the UserPromptSubmit hook starts in tens of milliseconds
and runs under any python3 (3.9+).
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import re
import shlex
import shutil
import stat
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

# Bump when the scan or the index layout changes, so cached indexes are rebuilt.
INDEX_VERSION = 2
LOAD_THRESHOLD = 0.70
ACTION_THRESHOLD = 0.30
NAMED_THRESHOLD = 0.50
# API limits: 255 options per Choice, 32k tokens per question, 64k per request.
MAX_CHOICE_OPTIONS = 255
QUESTION_TOKEN_BUDGET = 24_000
ONE_LINE_CHARS = 160
FULL_CHARS = 800
BODY_CHARS = 700
REQUEST_CHARS = 4000
SHORTLIST_SINGLE = 3
SHORTLIST_PER_GROUP = 2
DEFAULT_TIMEOUT_MS = 2000
DEFAULT_ENDPOINT = "https://api.typesafe.ai/v1/systemone"
DEFAULT_MODEL = "jev-latest"
HOOK_TIMEOUT_SECONDS = 5
LOG_MAX_BYTES = 1 << 20
SKIPPED_SOURCES = {"system", "loop_wakeup", "schedule_wakeup", "poll_event"}

WHICH = (
    "Which of these skills, if any, is the right one to load to help with the task "
    "in `request`?"
)
RERANK = (
    "Exactly one of these skills is the right one to load for the task in "
    "`request`. Which one? Read what each actually does, not just its name."
)
GATE_QUESTIONS = {
    "acts_on_user_system": (
        "Is the assistant being asked to act on the user's files, accounts, devices, "
        "or online services, rather than only to explain or advise?"
    ),
    "would_follow_documented_procedure": (
        "Would a careful expert answering this consult a specific documented "
        "procedure or set of commands, rather than answering from general "
        "understanding?"
    ),
    "prose_suffices": (
        "Could a knowledgeable generalist fully satisfy this request in prose, with "
        "no tools, no documentation, and no access to the user's files or accounts?"
    ),
}
INVERTED_GATES = {"prose_suffices"}
NAMED_QUESTION = (
    "Does the request ask for a specific named tool, format, template, or method to "
    "be used, rather than for general help?"
)
FITS_CRITERIA = {
    "true": (
        "The skill is built for the task in `request`: the same kind of work, a "
        "language or stack it supports, and the deliverable the request asks for."
    ),
    "false": (
        "The skill is built for a different kind of work, targets a different "
        "language or stack, or produces a different deliverable."
    ),
}

# Grouping only decides which skills share a ranking request once the directory no
# longer fits one Choice; every group's leaders are compared again in the second
# request, so a skill filed under the wrong domain is still found.
DOMAIN_RULES: tuple[tuple[str, str], ...] = (
    (
        "security",
        r"secur|vulnerab|attack|threat|exploit|pentest|secret|malware"
        r"|decompil|reverse.engineer|sarif|\bcve\b",
    ),
    ("testing", r"\btests?\b|testing|\btdd\b|\bqa\b|coverage|flaky|fixture|\be2e\b"),
    (
        "debugging-performance",
        r"debug|diagnos|root.cause|trac(e|ing)|profil|perform"
        r"|optimi[sz]|benchmark|latency|flamegraph|regression",
    ),
    ("review-refactoring", r"review|refactor|simplif|clean.?up|slop|\blint|dead code"),
    (
        "infra-cicd",
        r"\bci\b|ci/cd|pipeline|deploy|terraform|kubernetes|docker|cloud"
        r"|\baws\b|\bgcp\b|azure|infrastructure|release|github actions"
        r"|merge|commit|pull request|\bprs?\b|\bgit\b|monitor|incident"
        r"|\blogs?\b|metrics|datadog",
    ),
    (
        "architecture-data",
        r"architect|design|schema|migration|database|\bsql\b"
        r"|\bapi\b|domain model|\bplan|\bspec|requirement|prototyp",
    ),
    (
        "language-runtime",
        r"\bgo\b|golang|\brust\b|python|typescript|javascript"
        r"|swift|\bzsh\b|shell|\bsdk\b|library|framework|compiler"
        r"|\bcli\b|\bjson\b",
    ),
    (
        "ml-data-science",
        r"hugging ?face|dataset|training|fine.?tun|\bmodels?\b"
        r"|notebook|embedding|gradio|\bllm\b",
    ),
    (
        "docs-content",
        r"document|\bdocs?\b|readme|writing|markdown|translat|diagram"
        r"|slides?|\bpdf\b|spreadsheet|figma|chart|visuali",
    ),
    (
        "agent-workflow",
        r"agent|workflow|orchestrat|skill|memory|session|schedul"
        r"|\bloop\b|config|settings|\bhooks?\b|browser|automation",
    ),
)

DEFAULT_CASES: tuple[tuple[str, str], ...] = (
    (
        "feature implementation",
        "Implement cursor-based pagination for the GET /v1/orders endpoint in our Go "
        "service; the handler is in internal/api/orders.go and returns every row.",
    ),
    (
        "bug triage / debugging",
        "Our checkout worker started throwing `context deadline exceeded` after "
        "yesterday's deploy, but only under load. Find the root cause; the logs are in "
        "./logs/worker-*.log.",
    ),
    (
        "refactoring",
        "The 900-line BillingService class in billing/service.py mixes HTTP calls, "
        "retries and tax rules. Refactor it into smaller modules without changing "
        "behaviour.",
    ),
    (
        "unit / integration testing",
        "Write unit and integration tests for the new rate limiter in pkg/ratelimit, "
        "starting with a failing test for the burst case.",
    ),
    (
        "PR code review",
        "Review PR #482, which adds the OAuth device flow, for correctness bugs before "
        "I merge it.",
    ),
    (
        "security auditing",
        "Audit the changes on this branch for security vulnerabilities. I am worried "
        "about injection and secrets handling in the new upload endpoint.",
    ),
    (
        "performance optimization",
        "The JSON encoder benchmark regressed 30% since the last release. Profile it "
        "and make the hot path faster.",
    ),
    (
        "API / schema design",
        "Design the REST API and Postgres schema for a multi-tenant audit-log service: "
        "endpoints, tables, indexes, and how tenants are isolated.",
    ),
    (
        "CI/CD troubleshooting",
        "The GitHub Actions test job on my pull request is red with a failure I cannot "
        "reproduce locally. Work out why CI fails and fix it.",
    ),
    (
        "general / out of scope",
        "What is a good three-day itinerary for Kyoto in late November?",
    ),
)


class JevError(Exception):
    """A Jev request failed, timed out, or returned an unusable body."""


@dataclass
class Skill:
    """One entry of the skill directory."""

    name: str
    desc: str
    full: str
    body: str
    source: str
    path: str
    alias: str = ""
    domain: str = "general"


def config_dir() -> Path:
    """Return Claude Code's configuration directory."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def home_dir() -> Path:
    """Return the router's state directory (index, cases, log, installed copy)."""
    return Path(os.environ.get("SKILL_ROUTER_HOME") or config_dir() / "skill-router")


def project_dir(explicit: str | None = None) -> Path:
    """Return the workspace whose project-level skills and settings apply."""
    return Path(
        explicit or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    ).resolve()


def collapse(text: str) -> str:
    """Collapse every run of whitespace into one space."""
    return " ".join(text.split())


def one_line(text: str, limit: int = ONE_LINE_CHARS) -> str:
    """Shorten text to one line of at most `limit` characters, cut at a word."""
    text = collapse(text)
    if len(text) <= limit:
        return text
    head = text[: limit - 1]
    cut = head.rfind(" ")
    return (head[:cut] if cut > limit // 2 else head).rstrip(" ,;:.") + "…"


def est_tokens(text: str) -> int:
    """Estimate tokens conservatively (no tokenizer is published for Jev)."""
    return len(text.encode("utf-8")) // 3 + 1


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Split a Markdown file into its top-level YAML scalars and its body.

    Handles plain, quoted, multi-line and block (`>`, `|`) scalars, which is all a
    skill's `name` and `description` use. Nested mappings are flattened to text.
    """
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text
    meta: dict[str, str] = {}
    key = ""
    parts: list[str] = []

    def flush() -> None:
        if not key:
            return
        value = collapse(" ".join(parts))
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].replace('\\"', '"').replace("''", "'")
        meta[key] = value

    for line in lines[1:end]:
        match = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if match:
            flush()
            key, value = match.group(1), match.group(2).strip()
            parts = [] if re.fullmatch(r"[>|][+-]?", value) else [value]
        elif key and (line[:1] in " \t" or not line.strip()):
            parts.append(line.strip())
    flush()
    return meta, "\n".join(lines[end + 1 :])


def classify_domain(name: str, desc: str) -> str:
    """Assign a skill to the domain whose keywords it mentions most."""
    text = f"{name} {desc}".lower()
    best, best_hits = "general", 0
    for domain, pattern in DOMAIN_RULES:
        hits = len(re.findall(pattern, text))
        if hits > best_hits:
            best, best_hits = domain, hits
    return best


def read_skill(path: Path, name: str, source: str) -> Skill | None:
    """Read one SKILL.md or command file; None when the model cannot invoke it."""
    try:
        meta, body = parse_frontmatter(
            path.read_text(encoding="utf-8", errors="replace")
        )
    except OSError:
        return None
    if "true" in (meta.get("disable-model-invocation", ""), meta.get("hidden", "")):
        return None
    body = collapse(body)
    description = meta.get("description", "")
    if not description:
        description = one_line(re.sub(r"^#+\s*", "", body), FULL_CHARS)
    full = collapse(f"{description} {meta.get('when_to_use', '')}")[:FULL_CHARS]
    desc = one_line(description)
    alias = meta.get("name", "")
    return Skill(
        name,
        desc,
        full,
        body[:BODY_CHARS],
        source,
        str(path),
        alias if alias and alias != name.rsplit(":", 1)[-1] else "",
        classify_domain(name, desc),
    )


def _skill_files(root: Path) -> list[Path]:
    if (root / "SKILL.md").is_file():
        return [root / "SKILL.md"]
    return sorted(root.glob("*/SKILL.md")) if root.is_dir() else []


def _command_files(root: Path) -> list[tuple[Path, str]]:
    if root.is_file() and root.suffix == ".md":
        return [(root, root.stem)]
    if not root.is_dir():
        return []
    return [
        (path, ":".join(path.relative_to(root).with_suffix("").parts))
        for path in sorted(root.rglob("*.md"))
    ]


def scan_tree(
    base: Path,
    prefix: str,
    source: str,
    extra_skills: list[str],
    extra_commands: list[str],
) -> Iterator[Skill]:
    """Yield the skills and commands under one root (config dir, project, plugin)."""
    roots = [base / "skills"] + [base / p for p in extra_skills]
    for root in roots:
        for path in _skill_files(root):
            if "synced" in path.parts[-3:]:
                continue
            skill = read_skill(path, prefix + path.parent.name, source)
            if skill:
                yield skill
    for root in [base / "commands"] + [base / p for p in extra_commands]:
        for path, stem in _command_files(root):
            skill = read_skill(path, prefix + stem, source)
            if skill:
                yield skill


def read_json(path: Path) -> object:
    """Read a JSON file; None when it is missing or not valid JSON."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _as_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def settings_files(project: Path) -> dict[str, Path]:
    """Return the settings file of each scope, lowest precedence first."""
    return {
        "user": config_dir() / "settings.json",
        "project": project / ".claude" / "settings.json",
        "local": project / ".claude" / "settings.local.json",
    }


def plugin_installs() -> tuple[list[Path], dict[str, list[dict]]]:
    """Find every plugin registry and merge their entries, newest first per plugin.

    The registry can live outside the config directory (CLAUDE_CODE_PLUGIN_CACHE_DIR),
    and that variable is not set in every process that runs this script. Each
    install path names its own cache root, so a registry found in one place leads
    to the others.
    """
    queue = [config_dir() / "plugins" / "installed_plugins.json"]
    if os.environ.get("CLAUDE_CODE_PLUGIN_CACHE_DIR"):
        queue.append(
            Path(os.environ["CLAUDE_CODE_PLUGIN_CACHE_DIR"]) / "installed_plugins.json"
        )
    found: list[Path] = []
    merged: dict[str, list[dict]] = {}
    while queue:
        path = queue.pop()
        registry = read_json(path)
        if path in found or not isinstance(registry, dict):
            continue
        found.append(path)
        plugins = registry.get("plugins")
        for key, value in (plugins if isinstance(plugins, dict) else {}).items():
            for entry in value if isinstance(value, list) else [value]:
                if not isinstance(entry, dict):
                    continue
                merged.setdefault(key, []).append(entry)
                root, cache, _ = str(entry.get("installPath", "")).partition("/cache/")
                if cache:
                    queue.append(Path(root) / "installed_plugins.json")
    for entries in merged.values():
        entries.sort(key=lambda e: str(e.get("lastUpdated", "")), reverse=True)
    return sorted(found), merged


def _install_dir(entry: dict) -> Path | None:
    """Return the plugin directory of a registry entry, or its newest sibling."""
    install = Path(str(entry.get("installPath", "")))
    if install.is_dir():
        return install
    versions = [p for p in install.parent.glob("*") if p.is_dir()]
    return max(versions, key=lambda p: p.stat().st_mtime) if versions else None


def scan_plugins(project: Path) -> Iterator[Skill]:
    """Yield the skills of every enabled plugin that applies to this project."""
    enabled: dict[str, object] | None = None
    for path in settings_files(project).values():
        data = read_json(path)
        if isinstance(data, dict) and isinstance(data.get("enabledPlugins"), dict):
            enabled = {**(enabled or {}), **data["enabledPlugins"]}
    plugins = plugin_installs()[1]
    for key in sorted(plugins):
        if enabled is not None and enabled.get(key) is not True:
            continue
        for entry in plugins[key]:
            scoped = entry.get("projectPath")
            applies = not scoped or Path(scoped) in (project, *project.parents)
            install = _install_dir(entry) if applies else None
            if install is None:
                continue
            manifest = read_json(install / ".claude-plugin" / "plugin.json")
            manifest = manifest if isinstance(manifest, dict) else {}
            plugin = key.split("@")[0]
            yield from scan_tree(
                install,
                f"{plugin}:",
                f"plugin:{key}",
                _as_list(manifest.get("skills")),
                _as_list(manifest.get("commands")),
            )
            break


def partition(skills: list[Skill]) -> list[list[str]]:
    """Split skill names into groups that each fit one Choice question.

    One group when the whole directory fits. Otherwise whole domains are packed
    into as few groups as the option and token limits allow.
    """

    def cost(skill: Skill) -> int:
        return est_tokens(skill.name) + est_tokens(skill.desc) + 8

    if (
        len(skills) <= MAX_CHOICE_OPTIONS
        and sum(cost(s) for s in skills) <= QUESTION_TOKEN_BUDGET
    ):
        return [[s.name for s in skills]]
    domains: dict[str, list[Skill]] = {}
    for skill in skills:
        domains.setdefault(skill.domain, []).append(skill)
    bins: list[tuple[list[str], int]] = []
    for members in sorted(domains.values(), key=len, reverse=True):
        piece: list[str] = []
        tokens = 0
        pieces: list[tuple[list[str], int]] = []
        for skill in members:
            if piece and (
                len(piece) == MAX_CHOICE_OPTIONS
                or tokens + cost(skill) > QUESTION_TOKEN_BUDGET
            ):
                pieces.append((piece, tokens))
                piece, tokens = [], 0
            piece.append(skill.name)
            tokens += cost(skill)
        pieces.append((piece, tokens))
        for names, size in pieces:
            for i, (held, used) in enumerate(bins):
                if (
                    len(held) + len(names) <= MAX_CHOICE_OPTIONS
                    and used + size <= QUESTION_TOKEN_BUDGET
                ):
                    bins[i] = (held + names, used + size)
                    break
            else:
                bins.append((names, size))
    return [names for names, _ in bins]


def fingerprint(project: Path) -> str:
    """Hash the mtimes of everything the index is built from."""
    paths = [
        *plugin_installs()[0],
        *settings_files(project).values(),
        config_dir() / "skills",
        config_dir() / "commands",
        project / ".claude" / "skills",
        project / ".claude" / "commands",
        home_dir() / "extra-skills.json",
        home_dir() / "overrides.json",
    ]
    stamps = []
    for path in paths:
        try:
            stamps.append(f"{path}:{path.stat().st_mtime_ns}")
        except OSError:
            stamps.append(f"{path}:-")
    return hashlib.sha256("|".join(stamps).encode()).hexdigest()[:16]


def index_path(project: Path) -> Path:
    """Return the cache file holding the index of one workspace."""
    digest = hashlib.sha256(str(project).encode()).hexdigest()[:12]
    return home_dir() / f"index-{digest}.json"


def build_index(project: Path) -> dict:
    """Scan every installed skill and write the compact directory for a workspace."""
    found: dict[str, Skill] = {}
    sources = [
        scan_tree(project / ".claude", "", "project", [], []),
        scan_tree(config_dir(), "", "personal", [], []),
        scan_plugins(project),
    ]
    for source in sources:
        for skill in source:
            found.setdefault(skill.name, skill)
    extras = read_json(home_dir() / "extra-skills.json")
    for item in extras if isinstance(extras, list) else []:
        name, text = (
            str(item.get("name", "")),
            collapse(str(item.get("description", ""))),
        )
        if name:
            found.setdefault(
                name,
                Skill(
                    name,
                    one_line(text),
                    text[:FULL_CHARS],
                    "",
                    "extra",
                    "",
                    "",
                    classify_domain(name, text),
                ),
            )
    overrides = read_json(home_dir() / "overrides.json")
    for name, text in overrides.items() if isinstance(overrides, dict) else []:
        if text is None:
            found.pop(name, None)
        elif name in found:
            skill = found[name]
            skill.desc = one_line(str(text))
            skill.full = collapse(f"{text} {skill.full}")[:FULL_CHARS]
            skill.domain = classify_domain(name, skill.desc)
    skills = sorted(found.values(), key=lambda s: s.name)
    index = {
        "version": INDEX_VERSION,
        "project": str(project),
        "built_at": int(time.time()),
        "fingerprint": fingerprint(project),
        "groups": partition(skills),
        "skills": [asdict(s) for s in skills],
    }
    home_dir().mkdir(parents=True, exist_ok=True)
    write_atomic(index_path(project), json.dumps(index, ensure_ascii=False))
    return index


def load_index(project: Path) -> dict:
    """Return the cached index, rebuilding it when its inputs changed."""
    cached = read_json(index_path(project))
    if (
        isinstance(cached, dict)
        and cached.get("version") == INDEX_VERSION
        and cached.get("fingerprint") == fingerprint(project)
    ):
        return cached
    return build_index(project)


def write_atomic(path: Path, text: str, mode: int | None = None) -> None:
    """Replace a file in one step so a crash never leaves it half-written."""
    handle, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text)
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    except OSError:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


class Jev:
    """A keep-alive connection to the System One endpoint, bounded by a deadline.

    The verification request reuses the connection the ranking request opened,
    which saves a second TLS handshake on every route.
    """

    def __init__(self, deadline: float) -> None:
        self.deadline = deadline
        self.conn: http.client.HTTPConnection | None = None

    def close(self) -> None:
        """Drop the connection, if one is open."""
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def ask(self, state: dict, questions: dict) -> dict:
        """Send one System One request and return the parsed response body."""
        key = os.environ.get("TYPESAFE_API_KEY")
        if not key:
            raise JevError("TYPESAFE_API_KEY is not set")
        url = urlsplit(os.environ.get("SKILL_ROUTER_ENDPOINT") or DEFAULT_ENDPOINT)
        factory = (
            http.client.HTTPSConnection
            if url.scheme == "https"
            else http.client.HTTPConnection
        )
        payload = {
            "model": os.environ.get("SKILL_ROUTER_MODEL") or DEFAULT_MODEL,
            "state": state,
            "questions": questions,
        }
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        for reused in (self.conn is not None, False):
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise JevError("timeout")
            try:
                if self.conn is None:
                    self.conn = factory(url.netloc, timeout=remaining)
                self.conn.timeout = remaining
                if self.conn.sock is not None:
                    self.conn.sock.settimeout(remaining)
                self.conn.request(
                    "POST", url.path or "/", json.dumps(payload).encode(), headers
                )
                response = self.conn.getresponse()
                raw = response.read()
                break
            except (OSError, http.client.HTTPException) as error:
                self.close()
                # A kept-alive connection the server has since closed fails on
                # reuse. That says nothing about the endpoint, so open a new
                # connection once; a failure on a new connection is final.
                if not reused:
                    raise JevError(f"transport: {type(error).__name__}") from error
        if response.status != 200:
            raise JevError(f"http {response.status}")
        try:
            body = json.loads(raw)
        except ValueError as error:
            raise JevError("response is not JSON") from error
        if not isinstance(body, dict) or not isinstance(body.get("answers"), dict):
            raise JevError("response has no answers")
        return body


def rank_questions(names: list[str], by_name: dict[str, dict], gate: bool) -> dict:
    """Build the first request: rank one group, optionally with the gate nouls."""
    questions: dict[str, dict] = {
        "which": {
            "type": "choice",
            "instructions": WHICH,
            "criteria": {n: by_name[n]["desc"] or None for n in names},
        },
    }
    if gate:
        for key, text in GATE_QUESTIONS.items():
            questions[f"gate::{key}"] = {"type": "noul", "instructions": text}
        questions["named"] = {"type": "noul", "instructions": NAMED_QUESTION}
    return questions


def verify_questions(names: list[str], by_name: dict[str, dict]) -> dict:
    """Build the second request: re-read the shortlist with each skill's own text."""
    questions: dict[str, dict] = {
        "which": {
            "type": "choice",
            "instructions": RERANK,
            "criteria": {
                n: collapse(f"{by_name[n]['full']} — {by_name[n]['body']}")
                for n in names
            },
        },
    }
    for name in names:
        questions[f"fits::{name}"] = {
            "type": "noul",
            "instructions": (
                f"Does the skill '{name}' do the specific thing `request` "
                f"asks for? It is described as: {by_name[name]['full']}"
            ),
            "criteria": FITS_CRITERIA,
        }
    return questions


def needs_skill(gates: dict[str, float], named: float) -> tuple[bool, float]:
    """Decide from the gate nouls whether the request calls for a skill at all."""
    oriented = [1.0 - v if k in INVERTED_GATES else v for k, v in gates.items()]
    action = sum(oriented) / len(oriented) if oriented else 1.0
    return action >= ACTION_THRESHOLD or named >= NAMED_THRESHOLD, action


def decide(
    which: dict[str, float], fits: dict[str, float], threshold: float = LOAD_THRESHOLD
) -> dict:
    """Pick the skill to load from the second request's answers.

    A skill is eligible when its own `fits` noul reaches the threshold; among the
    eligible ones the Choice decides. The reported confidence is that noul: the
    probability that the skill does what the request asks for.
    """
    eligible = [name for name, p in fits.items() if p >= threshold]
    if eligible:
        winner = max(eligible, key=lambda n: which.get(n, 0.0))
        return {
            "decision": "load",
            "skill": winner,
            "confidence": fits[winner],
            "reason": "match",
        }
    best = max(fits, key=lambda n: (which.get(n, 0.0), fits[n])) if fits else None
    return {
        "decision": "fallback",
        "skill": None,
        "confidence": fits[best] if best else None,
        "candidate": best,
        "reason": f"below threshold {threshold:.2f}" if best else "no candidates",
    }


def _route(request: str, index: dict, deadline: float, use_gate: bool) -> dict:
    clients = [Jev(deadline) for _ in index["groups"]]
    try:
        return _ask_and_decide(request, index, clients, use_gate)
    finally:
        for client in clients:
            client.close()


def _ask_and_decide(
    request: str, index: dict, clients: list[Jev], use_gate: bool
) -> dict:
    by_name = {s["name"]: s for s in index["skills"]}
    groups: list[list[str]] = index["groups"]
    deadline = clients[0].deadline
    state = {"request": request[:REQUEST_CHARS]}
    answers: list[dict | None] = [None] * len(groups)
    errors: list[str] = []

    def rank(i: int) -> None:
        try:
            answers[i] = clients[i].ask(
                state, rank_questions(groups[i], by_name, i == 0)
            )
        except JevError as error:
            errors.append(str(error))

    threads = [
        threading.Thread(target=rank, args=(i,), daemon=True)
        for i in range(1, len(groups))
    ]
    for thread in threads:
        thread.start()
    rank(0)
    for thread in threads:
        thread.join(max(0.0, deadline - time.monotonic()))
    if errors or any(a is None for a in answers):
        raise JevError(errors[0] if errors else "timeout")
    bodies = [a for a in answers if a is not None]
    tokens = sum(b.get("usage", {}).get("input_tokens", 0) for b in bodies)
    first = bodies[0]["answers"]
    gates = {
        k[6:]: float(v["noul"]) for k, v in first.items() if k.startswith("gate::")
    }
    wanted, action = needs_skill(gates, float(first["named"]["noul"]))
    result: dict = {
        "model": bodies[0].get("model"),
        "groups": len(groups),
        "gate": {
            "action": round(action, 3),
            "named": round(float(first["named"]["noul"]), 3),
        },
    }
    per_group = SHORTLIST_SINGLE if len(groups) == 1 else SHORTLIST_PER_GROUP
    ranked: dict[str, float] = {}
    for body in bodies:
        probs = body["answers"]["which"]["probabilities"]
        for name in sorted(probs, key=lambda n: probs[n], reverse=True)[:per_group]:
            if name in by_name:
                ranked[name] = float(probs[name])
    if use_gate and not wanted:
        return {
            **result,
            "decision": "fallback",
            "skill": None,
            "confidence": None,
            "reason": "request does not call for a skill",
            "tokens": tokens,
            "candidates": [{"name": n, "rank": round(p, 3)} for n, p in ranked.items()],
        }
    shortlist = sorted(ranked, key=lambda n: ranked[n], reverse=True)
    second = clients[0].ask(state, verify_questions(shortlist, by_name))
    which = {
        n: float(p) for n, p in second["answers"]["which"]["probabilities"].items()
    }
    fits = {n: float(second["answers"][f"fits::{n}"]["noul"]) for n in shortlist}
    tokens += second.get("usage", {}).get("input_tokens", 0)
    return {
        **result,
        **decide(which, fits),
        "tokens": tokens,
        "candidates": [
            {
                "name": n,
                "rank": round(ranked[n], 3),
                "which": round(which.get(n, 0.0), 3),
                "fits": round(fits[n], 3),
            }
            for n in shortlist
        ],
    }


def route(request: str, index: dict, timeout_ms: int, use_gate: bool = True) -> dict:
    """Route one request; any failure or overrun becomes a fallback result."""
    started = time.monotonic()
    box: dict = {}

    def run() -> None:
        try:
            box["result"] = _route(
                request, index, started + timeout_ms / 1000, use_gate
            )
        except JevError as error:
            box["error"] = str(error)
        except (KeyError, TypeError, ValueError) as error:
            box["error"] = f"unexpected answer shape: {type(error).__name__}"

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout_ms / 1000)
    result = box.get("result") or {
        "decision": "fallback",
        "skill": None,
        "confidence": None,
        "reason": f"jev unavailable ({box.get('error', 'timeout')})",
    }
    result["ms"] = int((time.monotonic() - started) * 1000)
    return result


def log_decision(mode: str, request: str, result: dict) -> None:
    """Append one line per decision; the request is stored as a hash, not as text."""
    path = home_dir() / "route.jsonl"
    entry = {
        "ts": int(time.time()),
        "mode": mode,
        "request_sha": hashlib.sha256(request.encode()).hexdigest()[:12],
        "request_chars": len(request),
        **{
            k: result.get(k)
            for k in (
                "decision",
                "skill",
                "confidence",
                "reason",
                "ms",
                "tokens",
                "model",
                "groups",
            )
        },
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            lines = path.read_text(encoding="utf-8").splitlines()
            write_atomic(path, "\n".join(lines[len(lines) // 2 :]) + "\n")
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(entry) + "\n")
    except OSError:
        pass


def format_result(result: dict) -> str:
    """Render a routing result as the three lines an agent or a person reads."""
    confidence = result.get("confidence")
    shown = "n/a" if confidence is None else f"{confidence:.0%}"
    if result["decision"] != "load" and result.get("candidate"):
        shown += f" (best candidate: {result['candidate']})"
    return (
        f"skill: {result.get('skill') or 'None'}\nconfidence: {shown}\n"
        f"decision: {result['decision']} ({result['reason']}; "
        f"{result.get('ms', 0)} ms)"
    )


def hook_context(result: dict) -> str:
    """Word the note the automatic mode adds to a turn."""
    name, pct = result["skill"], f"{result['confidence']:.0%}"
    return (
        f"<skill-router>\nJev matched this request to the skill `{name}` "
        f"(confidence {pct}). If it directly fits what the user asked for, load "
        f"it with the Skill tool before starting and say so in one short line: "
        f'"Skill: {name} (Jev confidence {pct})". Ignore this if it does not '
        f"fit what the user actually asked for.\n</skill-router>"
    )


def run_hook(stdin_text: str, timeout_ms: int) -> str:
    """Handle one UserPromptSubmit event; return the JSON to print, or ''."""
    try:
        event = json.loads(stdin_text)
    except ValueError:
        return ""
    prompt = str(event.get("prompt", "")).strip()
    if event.get("source") in SKIPPED_SOURCES or len(prompt) < 12 or prompt[0] in "/!#":
        return ""
    project = project_dir(
        event.get("cwd") if not os.environ.get("CLAUDE_PROJECT_DIR") else None
    )
    result = route(prompt, load_index(project), timeout_ms)
    log_decision("auto", prompt, result)
    if result["decision"] != "load":
        return ""
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": hook_context(result),
            }
        }
    )


def installed_script() -> Path:
    """Return the stable copy of this script that the hook points at."""
    return home_dir() / "skill_router.py"


def install() -> Path:
    """Copy this script to the state directory so its path survives skill updates."""
    target, source = installed_script(), Path(__file__).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    if source != target.resolve() and (
        not target.exists() or target.read_bytes() != source.read_bytes()
    ):
        shutil.copyfile(source, target)
        os.chmod(target, 0o755)
    return target


def hook_command() -> str:
    """Return the shell command registered for the UserPromptSubmit hook."""
    # The python3 on PATH is a stable link; sys.executable can be a versioned path
    # that disappears on the next interpreter upgrade.
    python = shutil.which("python3") or sys.executable
    return f"{shlex.quote(python)} {shlex.quote(str(installed_script()))} hook"


def _is_router_entry(entry: object) -> bool:
    hooks = entry.get("hooks", []) if isinstance(entry, dict) else []
    return any(
        isinstance(h, dict)
        and "skill_router.py" in str(h.get("command", ""))
        and str(h.get("command", "")).rstrip().endswith(" hook")
        for h in hooks
    )


def auto_enabled(path: Path) -> bool:
    """Report whether a settings file registers the router hook."""
    data = read_json(path)
    entries = (
        data.get("hooks", {}).get("UserPromptSubmit", [])
        if isinstance(data, dict) and isinstance(data.get("hooks"), dict)
        else []
    )
    return any(_is_router_entry(e) for e in entries)


def set_auto(path: Path, enable: bool) -> bool:
    """Add or remove the router hook in one settings file; True when it changed."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError as error:
        raise SystemExit(
            f"{path} is not strict JSON ({error}); edit it by hand: add "
            f"a UserPromptSubmit command hook running: {hook_command()}"
        ) from error
    if not isinstance(data, dict):
        raise SystemExit(f"{path} does not hold a JSON object")
    hooks = data.setdefault("hooks", {})
    entries = [e for e in hooks.get("UserPromptSubmit", []) if not _is_router_entry(e)]
    if enable:
        entries.append(
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(),
                        "timeout": HOOK_TIMEOUT_SECONDS,
                    }
                ]
            }
        )
    if entries:
        hooks["UserPromptSubmit"] = entries
    else:
        hooks.pop("UserPromptSubmit", None)
    if not hooks:
        del data["hooks"]
    indent = re.search(r"^([ \t]+)\S", text, re.M)
    rendered = (
        json.dumps(data, indent=indent.group(1) if indent else 2, ensure_ascii=False)
        + "\n"
    )
    if rendered == text or (not path.exists() and not enable):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
    write_atomic(path, rendered, mode)
    return True


def load_cases(path: Path) -> list[dict]:
    """Read the validation cases, creating the template on first use."""
    cases = read_json(path)
    if isinstance(cases, list):
        return cases
    cases = [
        {
            "category": category,
            "request": request,
            "accept": [] if i == len(DEFAULT_CASES) - 1 else None,
        }
        for i, (category, request) in enumerate(DEFAULT_CASES)
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(cases, indent=2, ensure_ascii=False) + "\n")
    return cases


def judge(case: dict, result: dict) -> str:
    """Grade one routed case against the skills accepted for it.

    `accept` lists the skill names that count as correct. An empty list, or the
    entry "None", means that loading nothing is correct; null means not graded yet.
    """
    accept = case.get("accept")
    if accept is None:
        return "unjudged"
    if result["decision"] != "load":
        if not accept or "None" in accept:
            return "pass"
        return "fail (error)" if "unavailable" in result["reason"] else "fail (miss)"
    return "pass" if result["skill"] in accept else "fail (wrong)"


def validation_report(cases: list[dict], results: list[dict], index: dict) -> str:
    """Render the validation table and the evidence behind every failure."""
    by_name = {s["name"]: s for s in index["skills"]}
    rows = [
        "| # | Category | Engineering request | Selected skill | Confidence | "
        "Correctness |",
        "|---|---|---|---|---|---|",
    ]
    details: list[str] = []
    verdicts = [judge(c, r) for c, r in zip(cases, results)]
    for i, (case, result, verdict) in enumerate(zip(cases, results, verdicts), 1):
        confidence = result.get("confidence")
        shown = "n/a" if confidence is None else f"{confidence:.0%}"
        if result["decision"] != "load" and result.get("candidate"):
            shown += f" ({result['candidate']})"
        request = case["request"].replace("|", "\\|")
        rows.append(
            f"| {i} | {case.get('category', '')} | {request} | "
            f"{result.get('skill') or 'None'} | {shown} | {verdict} |"
        )
        if verdict.startswith("fail"):
            details.append(
                f"\nCase {i} ({verdict}): {result['reason']}; gate {result.get('gate')}"
            )
            for cand in result.get("candidates", []):
                details.append(
                    f"  candidate {cand} :: "
                    f"{by_name.get(cand['name'], {}).get('desc', '')}"
                )
            for name in case.get("accept") or []:
                if name == "None":
                    continue
                details.append(
                    f"  accepted {name} :: "
                    f"{by_name.get(name, {}).get('desc', 'NOT IN INDEX')}"
                )
    times = sorted(r.get("ms", 0) for r in results)
    summary = (
        f"\npass {sum(v == 'pass' for v in verdicts)}/{len(cases)}; "
        f"wrong {sum('wrong' in v for v in verdicts)}; "
        f"miss {sum('miss' in v for v in verdicts)}; "
        f"error {sum('error' in v for v in verdicts)}; "
        f"unjudged {sum(v == 'unjudged' for v in verdicts)}; "
        f"latency median {times[len(times) // 2]} ms, max {times[-1]} ms; "
        f"tokens {sum(r.get('tokens') or 0 for r in results)}"
    )
    expected = ["\nExpected answers, fixed before routing:"] + [
        f"  {i}: {'not set' if c.get('accept') is None else c['accept'] or ['None']}"
        for i, c in enumerate(cases, 1)
    ]
    return "\n".join(rows + [summary] + expected + details)


def describe_index(index: dict) -> str:
    """Summarise the index: size, sources, and how it is sent to Jev."""
    skills, groups = index["skills"], index["groups"]
    sources: dict[str, int] = {}
    for skill in skills:
        kind = skill["source"].split(":")[0]
        sources[kind] = sources.get(kind, 0) + 1
    tokens = sum(est_tokens(s["name"]) + est_tokens(s["desc"]) + 8 for s in skills)
    sizes = ", ".join(str(len(g)) for g in groups)
    mode = (
        "one ranking request"
        if len(groups) == 1
        else f"{len(groups)} parallel ranking requests ({sizes} skills)"
    )
    origin = ", ".join(f"{k} {v}" for k, v in sorted(sources.items()))
    return (
        f"{len(skills)} skills ({origin}); about {tokens} tokens; {mode}, "
        f"then one verification request"
    )


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface."""
    parser = argparse.ArgumentParser(prog="skill_router.py", description=__doc__)
    parser.add_argument("--project", help="workspace directory (default: current)")
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=int(os.environ.get("SKILL_ROUTER_TIMEOUT_MS") or DEFAULT_TIMEOUT_MS),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup", help="install the script, build the index, report status")
    sub.add_parser("index", help="rebuild the skill index")
    listing = sub.add_parser("list", help="print the compact skill directory")
    listing.add_argument("--domain")
    router = sub.add_parser("route", help="route one request")
    router.add_argument("request")
    router.add_argument("--json", action="store_true")
    router.add_argument("--explain", action="store_true")
    validator = sub.add_parser("validate", help="route the validation cases")
    validator.add_argument("--cases")
    auto = sub.add_parser("auto", help="switch automatic routing")
    auto.add_argument("state", choices=["on", "off", "status"])
    auto.add_argument("--scope", choices=["local", "project", "user"])
    sub.add_parser("hook", help="UserPromptSubmit hook entry point")
    args = parser.parse_args(argv)
    project = project_dir(args.project)

    if args.command == "hook":
        output = run_hook(sys.stdin.read(), args.timeout_ms)
        if output:
            print(output, flush=True)
        os._exit(0)
    if args.command == "setup":
        print(f"installed: {install()}")
        print(f"index: {describe_index(build_index(project))}")
        cases_file = home_dir() / "validation-cases.json"
        load_cases(cases_file)
        print(f"validation cases: {cases_file}")
        args.command, args.state = "auto", "status"
    if args.command == "index":
        print(describe_index(build_index(project)))
    elif args.command == "list":
        for skill in load_index(project)["skills"]:
            if not args.domain or skill["domain"] == args.domain:
                print(f"{skill['name']} [{skill['domain']}]: {skill['desc']}")
    elif args.command == "route":
        result = route(args.request, load_index(project), args.timeout_ms)
        log_decision("manual", args.request, result)
        print(
            json.dumps(result, ensure_ascii=False)
            if args.json
            else format_result(result)
        )
        if args.explain and not args.json:
            print(f"gate: {result.get('gate')}")
            for candidate in result.get("candidates", []):
                print(f"  {candidate}")
    elif args.command == "validate":
        index = load_index(project)
        cases = load_cases(
            Path(args.cases) if args.cases else home_dir() / "validation-cases.json"
        )
        results = [route(c["request"], index, args.timeout_ms) for c in cases]
        print(validation_report(cases, results, index))
    elif args.command == "auto":
        files = settings_files(project)
        if args.state != "status":
            enable = args.state == "on"
            if enable:
                install()
            # "on" writes one scope (local unless named); "off" without a scope
            # clears every scope, so one command always stops the routing.
            scopes = [args.scope or "local"] if args.scope or enable else list(files)
            for scope in scopes:
                changed = set_auto(files[scope], enable)
                if changed or args.scope or enable:
                    print(
                        f"automatic routing {args.state} in {files[scope]} "
                        f"({'updated' if changed else 'already set'}); applies to "
                        f"sessions started after this change"
                    )
        active = [scope for scope, path in files.items() if auto_enabled(path)]
        print(f"automatic routing: {'ON: ' + ', '.join(active) if active else 'OFF'}")
        has_key = bool(os.environ.get("TYPESAFE_API_KEY"))
        print(f"api key: {'present' if has_key else 'MISSING'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
