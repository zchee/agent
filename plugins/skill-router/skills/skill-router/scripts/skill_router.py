#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Route an engineering request to the best-matching installed skill with Jev.

Jev (TypeSafe's System One model) answers typed questions only: it ranks the skill
directory and scores the top candidates. Every decision (threshold, fallback, what
gets loaded) is made in this file. Routing sends POST /v1/systemone to TypeSafe or
to OpenRouter (which serves the same wire format), or, when named, POST
/v1beta/decisions to Google's Decisions API (gemini-decision-2), which asks the
same question types in its own envelope, or to the same Decisions API on Vertex AI
(gemini-decision-2, a Google Cloud preview) with an OAuth access token; the
`models` command sends one GET for the provider's model list. Nothing a model
returns is executed: a Choice can only name an option that was sent.

Standard library only, so the UserPromptSubmit hook starts in tens of milliseconds
and runs under any python3 (3.9+).
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.client
import json
import math
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import SplitResult, urlsplit

# Bump when the scan or the index layout changes, so cached indexes are rebuilt.
INDEX_VERSION = 3
HOSTS = ("claude", "agy")
HOST_ALIASES = {"claude": "claude", "agy": "agy", "antigravity": "agy"}
AGY_DOT_DIRS = (".agents", ".agent", "_agents", "_agent")
AGY_MANIFEST_PATHS: tuple[tuple[str, ...], ...] = (
    (".antigravity-plugin", "plugin.json"),
    (".gemini-plugin", "plugin.json"),
    ("plugin.json",),
)
CLAUDE_ENV_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_PROJECT_DIR")
AGY_ENV_MARKERS = (
    "ANTIGRAVITY_AGENT",
    "ANTIGRAVITY_CONVERSATION_ID",
    "ANTIGRAVITY_APP_DATA_DIR",
)
AGY_PLUGIN_LIST_TIMEOUT_S = 3.0
TRANSCRIPT_TAIL_BYTES = 16_384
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
# Vertex AI's first route after about 20 idle minutes took 2.7 s on 2026-12-14
# (token 0.6 s, first request 1.7 s), where warm routes took 0.8 to 1.7 s; at
# the shared 2 s deadline every such route fell back. The budget still has to
# fit, with interpreter start-up, inside HOOK_TIMEOUT_SECONDS.
VERTEX_TIMEOUT_MS = 4000
DEFAULT_MODEL = "jev-latest"
GEMINI_DEFAULT_MODEL = "gemini-decision-2"
VERTEX_DEFAULT_MODEL = "gemini-decision-2"
# A Google Cloud project ID (6-30 characters) or project number, as it may appear
# in a request path; anything else would let a variable rewrite the URL.
PROJECT_SHAPE = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]|[0-9]{1,20}")
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}
MODEL_CHARS = 200
MODELS_TIMEOUT_MS = 10_000
ERROR_CHARS = 120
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
    """A Jev request failed, timed out, or returned an unusable body.

    `detail` is the provider's own message. It is shown with the result and kept
    out of the log, because a provider may quote the request in it.
    """

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(reason)
        self.detail = detail


@dataclass(frozen=True)
class Provider:
    """A service that answers the router's typed questions.

    `wire` names the request format: "systemone" for TypeSafe's System One API
    (also served by OpenRouter), "gemini" for Google's Decisions API, which asks
    the same question types in a different envelope. `jev` says whether the
    provider serves Jev, so that SKILL_ROUTER_MODEL, which names a Jev version,
    is never sent to one that does not. `by_name` keeps a provider out of the
    key-based default: its key is often set for other tools, and the request and
    the skill directory must not go to a new vendor unless it was named.

    Vertex AI needs three things the API-key providers do not: a project in the
    endpoint path (`{project}`, read from `project_envs`), a short-lived OAuth
    token in place of a key (`token_command` prints one when no key variable is
    set), and a model list that is not fetched (`static_models`, because no list
    endpoint is documented for the preview).
    """

    name: str
    key_env: str
    endpoint: str
    models_query: str = ""
    default_model: str = DEFAULT_MODEL
    wire: str = "systemone"
    jev: bool = True
    by_name: bool = False
    # Variables read, in order, when `key_env` is not set.
    fallback_key_envs: tuple[str, ...] = ()
    # "Authorization" sends `Bearer <key>`; any other name carries the bare key.
    key_header: str = "Authorization"
    # Run, without a shell, when no key variable is set; prints the credential.
    token_command: tuple[str, ...] = ()
    # Variables read, in order, for the `{project}` in `endpoint`.
    project_envs: tuple[str, ...] = ()
    # (name, note) pairs `models` prints instead of asking the provider.
    static_models: tuple[tuple[str, str], ...] = ()
    # Deadline of a whole route when neither --timeout-ms nor
    # SKILL_ROUTER_TIMEOUT_MS names one.
    timeout_ms: int = DEFAULT_TIMEOUT_MS

    @property
    def key_envs(self) -> tuple[str, ...]:
        """Return every variable that can hold the API key, in the order read."""
        return (self.key_env, *self.fallback_key_envs)

    def api_key(self) -> tuple[str, str] | None:
        """Return the first API key set and the variable it came from."""
        for env in self.key_envs:
            value = os.environ.get(env)
            if value:
                return value, env
        return None

    def key_names(self) -> str:
        """Name the variables that can hold the key, for messages."""
        return " or ".join(self.key_envs)

    def credential(self, deadline: float) -> str:
        """Return the key or token to send, running `token_command` if needed.

        The command's output is never stored: one route fetches one token and
        drops it, so nothing secret is left in the state directory.
        """
        found = self.api_key()
        if found is not None:
            if not header_safe(found[0]):
                raise JevError(f"{found[1]} holds whitespace or a control character")
            return found[0]
        if not self.token_command:
            raise JevError(f"{self.key_names()} is not set")
        return run_token_command(self.token_command, deadline, self.key_names())

    def project(self) -> tuple[str, str] | None:
        """Return the project the endpoint names and the variable it came from."""
        for env in self.project_envs:
            value = (os.environ.get(env) or "").strip()
            if value:
                return value, env
        return None

    def url(self) -> SplitResult:
        """Return the endpoint, which SKILL_ROUTER_ENDPOINT replaces whole."""
        override = os.environ.get("SKILL_ROUTER_ENDPOINT")
        if override:
            url = urlsplit(override)
            # A fetched token is the account's cloud-platform credential, not a
            # key for one service: it may go to a local test server or to a
            # Google endpoint over TLS, never to a mock or vendor left in the
            # variable from another provider's run.
            host = (url.hostname or "").lower()
            if self.token_command and not (
                host in LOOPBACK_HOSTS
                or (url.scheme == "https" and host.endswith(".googleapis.com"))
            ):
                raise JevError(
                    f"SKILL_ROUTER_ENDPOINT must be a loopback address or an "
                    f"https googleapis.com host for {self.name}"
                )
            return url
        if "{project}" not in self.endpoint:
            return urlsplit(self.endpoint)
        found = self.project()
        if found is None:
            raise JevError(f"{' or '.join(self.project_envs)} is not set")
        if not PROJECT_SHAPE.fullmatch(found[0]):
            raise JevError(f"{found[1]} is not a Google Cloud project ID or number")
        return urlsplit(self.endpoint.replace("{project}", found[0]))

    @property
    def model_env(self) -> str:
        """Return the variable that names the model for this provider only."""
        return f"SKILL_ROUTER_{self.name.upper()}_MODEL"

    def auth_headers(self, key: str) -> dict[str, str]:
        """Return the header that carries the API key to this provider."""
        if self.key_header == "Authorization":
            return {"Authorization": f"Bearer {key}"}
        return {self.key_header: key}


def header_safe(value: str) -> bool:
    """Say whether a credential can be sent as one header value.

    A line break would start a header of its own, and http.client sends a line
    break followed by a space as a folded header instead of refusing it.
    """
    return bool(value) and not any(c.isspace() or not c.isprintable() for c in value)


def _kill_group(process: subprocess.Popen) -> None:
    """Kill every process left in the session `process` was started in."""
    killpg = getattr(os, "killpg", None)  # POSIX only
    if killpg is None:
        process.kill()
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        killpg(process.pid, signal.SIGKILL)


def run_token_command(command: tuple[str, ...], deadline: float, keys: str) -> str:
    """Run `command` within the deadline and return the token it prints.

    A missing program, a failure or an overrun is a JevError, so the route falls
    back instead of crashing the hook; the hook's PATH is not always the shell's.
    The command runs in a session of its own and the result is read when it
    exits, not when its pipes close: a helper it started in the background could
    hold them open past the deadline. Then the whole session is killed, at exit
    or at the deadline, so nothing it started outlives the route. Its first
    stderr line is kept as the detail, since gcloud says there why it has no
    token (for example, that the login must be renewed).
    """
    program = shutil.which(command[0])
    # A relative result means PATH holds "." or an empty entry, which would run
    # a program of that name from the directory the hook happens to run in.
    if program is None or not os.path.isabs(program):
        raise JevError(f"{keys} is not set and {command[0]} is not on PATH")
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise JevError("timeout")
    try:
        process = subprocess.Popen(
            [program, *command[1:]],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as error:
        raise JevError(f"{command[0]}: {type(error).__name__}") from error
    output: dict[str, bytes] = {}
    readers = [
        threading.Thread(
            target=lambda n=name, f=stream: output.__setitem__(n, f.read()),
            daemon=True,
        )
        for name, stream in (("out", process.stdout), ("err", process.stderr))
    ]
    for reader in readers:
        reader.start()
    try:
        returncode = process.wait(timeout=remaining)
    except subprocess.TimeoutExpired as error:
        raise JevError("timeout") from error
    finally:
        _kill_group(process)
        process.wait()
        for reader in readers:
            reader.join(max(0.0, deadline - time.monotonic()))
        for stream in (process.stdout, process.stderr):
            if stream is not None:
                stream.close()
    if "out" not in output or "err" not in output:
        raise JevError("timeout")
    shown = " ".join(command)
    if returncode != 0:
        lines = output["err"].decode(errors="replace").splitlines()
        first = next((ln for ln in lines if ln.strip()), "")
        raise JevError(
            f"{shown} failed (exit {returncode})",
            one_line(printable(first), ERROR_CHARS),
        )
    token = output["out"].decode(errors="replace").strip()
    if not header_safe(token):
        raise JevError(f"{shown} printed no usable token")
    return token


@dataclass(frozen=True)
class Selection:
    """The provider and model a caller named; None leaves one to the environment."""

    provider: str | None = None
    model: str | None = None


# In the order they are tried when no provider is named: a workspace that already
# has a TypeSafe key keeps calling TypeSafe after an OpenRouter key is added.
PROVIDERS: dict[str, Provider] = {
    provider.name: provider
    for provider in (
        Provider(
            "typesafe", "TYPESAFE_API_KEY", "https://api.typesafe.ai/v1/systemone"
        ),
        Provider(
            "openrouter",
            "OPENROUTER_API_KEY",
            "https://openrouter.ai/api/v1/systemone",
            "output_modalities=decisions",
        ),
        Provider(
            "gemini",
            "GEMINI_API_KEY",
            "https://generativelanguage.googleapis.com/v1beta/decisions",
            "pageSize=1000",
            default_model=GEMINI_DEFAULT_MODEL,
            wire="gemini",
            jev=False,
            by_name=True,
            # Google's SDKs read both names and prefer GOOGLE_API_KEY. Here the
            # Gemini-specific name wins: GOOGLE_API_KEY is often a key for other
            # Google APIs, which the Gemini API rejects as invalid.
            fallback_key_envs=("GOOGLE_API_KEY",),
            key_header="x-goog-api-key",
        ),
        Provider(
            "vertex",
            "SKILL_ROUTER_VERTEX_ACCESS_TOKEN",
            "https://aiplatform.googleapis.com/v1beta1/projects/{project}"
            "/locations/global/decisions",
            default_model=VERTEX_DEFAULT_MODEL,
            wire="gemini",
            jev=False,
            by_name=True,
            # The token of the account gcloud is logged in as, as in Google's
            # guide for the preview. A token set in the variable wins, for
            # shells without gcloud; it expires after about an hour.
            token_command=("gcloud", "auth", "print-access-token"),
            project_envs=("SKILL_ROUTER_VERTEX_PROJECT", "GOOGLE_CLOUD_PROJECT"),
            static_models=(
                (VERTEX_DEFAULT_MODEL, "Gemini Decision 2"),
                ("gemini-decision-exp2", "Gemini Decision 2 (preview)"),
                ("gemini-decision-exp", "Gemini Decision 1 (preview)"),
            ),
            timeout_ms=VERTEX_TIMEOUT_MS,
        ),
    )
}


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


def claude_config_dir() -> Path:
    """Return Claude Code's configuration directory."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def gemini_dir() -> Path:
    """Return Antigravity/Gemini's root directory."""
    return Path(os.environ.get("GEMINI_HOME") or Path.home() / ".gemini")


def gemini_config_dir() -> Path:
    """Return Antigravity's global configuration directory."""
    return gemini_dir() / "config"


def config_dir(host: str | None = None) -> Path:
    """Return the active host's configuration directory."""
    return gemini_config_dir() if host == "agy" else claude_config_dir()


def _path_under(path: Path, root: Path) -> bool:
    try:
        return path.is_relative_to(root)
    except ValueError:
        return False


def _classify_script_path(
    script: Path,
    gemini_roots: tuple[Path, ...],
    claude_roots: tuple[Path, ...],
) -> str | None:
    if any(_path_under(script, root) for root in gemini_roots):
        return "agy"
    if any(_path_under(script, root) for root in claude_roots):
        return "claude"
    if any(part in script.parts for part in AGY_DOT_DIRS):
        return "agy"
    if "claude-agent-plugins" in script.parts or ".claude" in script.parts:
        return "claude"
    return None


def _resolved_roots(*paths: Path) -> tuple[Path, ...]:
    roots: list[Path] = []
    for path in paths:
        try:
            roots.append(path.resolve())
        except OSError:
            continue
    return tuple(roots)


def resolve_host(
    explicit: str | None = None, script_path: Path | None = None
) -> str:
    """Return the host name ('claude' or 'agy').

    Order: explicit argument or SKILL_ROUTER_HOST, logical then resolved
    installed/plugin location of the script, active session environment
    variables, then 'claude'.
    """
    raw = (explicit or os.environ.get("SKILL_ROUTER_HOST") or "").strip().lower()
    if raw:
        normalized = HOST_ALIASES.get(raw)
        if normalized is None:
            raise JevError(f"unknown host {raw[:32]!r}, expected claude or agy")
        return normalized
    raw_script = script_path or Path(__file__)
    g_dir, g_cfg, c_dir = gemini_dir(), gemini_config_dir(), claude_config_dir()
    logical = Path(os.path.abspath(raw_script))
    logical_match = _classify_script_path(
        logical,
        (Path(os.path.abspath(g_dir)), Path(os.path.abspath(g_cfg))),
        (Path(os.path.abspath(c_dir)),),
    )
    if logical_match is not None:
        return logical_match
    try:
        resolved = logical.resolve()
    except OSError:
        resolved = None
    if resolved is not None:
        resolved_match = _classify_script_path(
            resolved,
            _resolved_roots(g_dir, g_cfg),
            _resolved_roots(c_dir),
        )
        if resolved_match is not None:
            return resolved_match
    if any(os.environ.get(name) for name in CLAUDE_ENV_MARKERS):
        return "claude"
    if any(os.environ.get(name) for name in AGY_ENV_MARKERS):
        return "agy"
    return "claude"


def home_dir(host: str | None = None) -> Path:
    """Return the router's state directory (index, cases, log, installed copy)."""
    if os.environ.get("SKILL_ROUTER_HOME"):
        return Path(os.environ["SKILL_ROUTER_HOME"])
    base = gemini_dir() if host == "agy" else claude_config_dir()
    return base / "skill-router"


def project_dir(explicit: str | None = None, host: str = "claude") -> Path:
    """Return the workspace whose project-level skills and settings apply."""
    if explicit:
        return Path(explicit).resolve()
    if host == "claude" and os.environ.get("CLAUDE_PROJECT_DIR"):
        return Path(os.environ["CLAUDE_PROJECT_DIR"]).resolve()
    return Path(os.getcwd()).resolve()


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


def read_skill(
    path: Path, name: str, source: str, unprefixed: bool = False
) -> Skill | None:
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
    alias = meta.get("name", "").strip()
    if unprefixed:
        name = alias or path.parent.name
        alias = ""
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


def settings_files(project: Path, host: str = "claude") -> dict[str, Path]:
    """Return the settings or hooks file of each scope, lowest precedence first."""
    if host == "agy":
        ws_dir = next(
            (project / name for name in AGY_DOT_DIRS if (project / name).is_dir()),
            project / ".agents",
        )
        return {
            "user": gemini_config_dir() / "hooks.json",
            "project": ws_dir / "hooks.json",
        }
    return {
        "user": claude_config_dir() / "settings.json",
        "project": project / ".claude" / "settings.json",
        "local": project / ".claude" / "settings.local.json",
    }


def _agy_repo_root(project: Path) -> Path:
    """Return the nearest ancestor containing .git or .jj, or project itself."""
    for candidate in (project, *project.parents):
        if (candidate / ".git").exists() or (candidate / ".jj").exists():
            return candidate
    return project


def _agy_workspace_roots(project: Path) -> tuple[Path, list[Path]]:
    """Return (repo_root, dot_dirs) walking from project up to repo_root."""
    repo_root = _agy_repo_root(project)
    dot_dirs: list[Path] = []
    for candidate in (project, *project.parents):
        for name in AGY_DOT_DIRS:
            dot = candidate / name
            if dot.is_dir():
                dot_dirs.append(dot)
        if candidate == repo_root:
            break
    return repo_root, dot_dirs


def _resolve_agy_path(raw: str, base_dir: Path, repo_root: Path) -> Path:
    """Resolve an entry or inherits path from an Antigravity JSON config."""
    if raw.startswith("/"):
        return Path(raw)
    if raw == "~":
        return Path.home()
    if raw.startswith("~/"):
        return Path.home() / raw[2:]
    candidate = base_dir / raw
    if candidate.exists() or base_dir == repo_root:
        return candidate
    fallback = repo_root / raw
    return fallback if fallback.exists() else candidate


def _agy_match_exclude(item_dir: Path, patterns: list[str]) -> bool:
    posix = item_dir.as_posix()
    for pat in patterns:
        if "/" in pat:
            if posix.endswith(pat):
                return True
        elif item_dir.name == pat:
            return True
    return False


def _agy_match_include(
    item_dir: Path, patterns: list[str], entry_dir: Path | None
) -> bool:
    posix = item_dir.as_posix()
    for pat in patterns:
        if "/" not in pat:
            if item_dir.name == pat:
                return True
        elif entry_dir is not None:
            if pat.startswith("/") or ".." in Path(pat).parts:
                continue
            try:
                if (entry_dir / pat).resolve() == item_dir.resolve():
                    return True
            except OSError:
                continue
        elif posix.endswith(pat):
            return True
    return False


def _expand_agy_json_config(
    manifest_path: Path,
    base_dir: Path,
    repo_root: Path,
    seen: set[Path] | None = None,
) -> tuple[list[Path], list[Path]]:
    """Expand an Antigravity skills.json or plugins.json manifest.

    Returns (touched_paths, matched_item_dirs) where touched_paths holds the
    manifest files and scanned entry directories for cache fingerprinting.
    """
    seen = set() if seen is None else seen
    if not manifest_path.is_file():
        return [], []
    try:
        resolved_manifest = manifest_path.resolve()
    except OSError:
        return [], []
    if resolved_manifest in seen:
        return [], []
    seen.add(resolved_manifest)
    touched: list[Path] = [manifest_path]
    data = read_json(manifest_path)
    if not isinstance(data, dict):
        return touched, []
    items: list[Path] = []
    inherits = data.get("inherits")
    for spec in inherits if isinstance(inherits, list) else []:
        if not isinstance(spec, dict) or not isinstance(spec.get("path"), str):
            continue
        parent_path = _resolve_agy_path(spec["path"], base_dir, repo_root)
        parent_touched, parent_items = _expand_agy_json_config(
            parent_path, parent_path.parent, repo_root, seen
        )
        touched.extend(parent_touched)
        include = (
            _as_list(spec["include_only"])
            if isinstance(spec.get("include_only"), list)
            else None
        )
        exclude = _as_list(spec.get("exclude"))
        for item_dir in parent_items:
            if include is not None and not _agy_match_include(item_dir, include, None):
                continue
            if _agy_match_exclude(item_dir, exclude):
                continue
            items.append(item_dir)
    entries = data.get("entries")
    for spec in entries if isinstance(entries, list) else []:
        if not isinstance(spec, dict) or not isinstance(spec.get("path"), str):
            continue
        entry_dir = _resolve_agy_path(spec["path"], base_dir, repo_root)
        touched.append(entry_dir)
        if not entry_dir.is_dir():
            continue
        include = (
            _as_list(spec["include_only"])
            if isinstance(spec.get("include_only"), list)
            else None
        )
        exclude = _as_list(spec.get("exclude"))
        try:
            children = sorted(p for p in entry_dir.iterdir() if p.is_dir())
        except OSError:
            continue
        for item_dir in children:
            if include is not None and not _agy_match_include(
                item_dir, include, entry_dir
            ):
                continue
            if _agy_match_exclude(item_dir, exclude):
                continue
            items.append(item_dir)
    return touched, items


def _agy_plugin_manifest(plugin_dir: Path) -> dict | None:
    """Read an Antigravity plugin manifest in loader precedence order."""
    for parts in AGY_MANIFEST_PATHS:
        path = plugin_dir.joinpath(*parts)
        if path.is_file():
            data = read_json(path)
            return data if isinstance(data, dict) else {}
    return None


def _agy_cli_enabled_plugins(run: bool | None = None) -> dict[Path, bool]:
    """Query `agy plugin list --json` for effective enablement keyed by path.

    Skipped in hook runs and when GEMINI_HOME isolates a test environment (unless
    explicitly requested via `run=True`). Never reads config.json.
    """
    if run is None:
        run = "GEMINI_HOME" not in os.environ
    if not run:
        return {}
    program = shutil.which("agy")
    if program is None or not os.path.isabs(program):
        return {}
    try:
        done = subprocess.run(
            [program, "plugin", "list", "--json"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=AGY_PLUGIN_LIST_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    if done.returncode != 0:
        return {}
    try:
        items = json.loads(done.stdout)
    except ValueError:
        return {}
    if not isinstance(items, list):
        return {}
    state: dict[Path, bool] = {}
    for item in items:
        if (
            isinstance(item, dict)
            and isinstance(item.get("path"), str)
            and isinstance(item.get("enabled"), bool)
        ):
            try:
                state[Path(item["path"]).resolve()] = item["enabled"]
            except OSError:
                continue
    return state


def _scan_agy_skill_dir(skill_dir: Path, source: str) -> Iterator[Skill]:
    """Yield one skill from a directory containing SKILL.md."""
    skill_md = skill_dir / "SKILL.md"
    if skill_md.is_file():
        skill = read_skill(skill_md, "", source, unprefixed=True)
        if skill:
            yield skill


def _scan_agy_skills_root(root: Path, source: str) -> Iterator[Skill]:
    """Yield skills from a skills root directory (either one skill or children)."""
    for path in _skill_files(root):
        skill = read_skill(path, "", source, unprefixed=True)
        if skill:
            yield skill


def _scan_agy_plugin(
    plugin_dir: Path, enabled_map: dict[Path, bool]
) -> Iterator[Skill]:
    """Yield the skills of one enabled Antigravity plugin directory."""
    manifest = _agy_plugin_manifest(plugin_dir)
    if manifest is None:
        return
    try:
        resolved = plugin_dir.resolve()
    except OSError:
        resolved = plugin_dir
    if resolved in enabled_map:
        if not enabled_map[resolved]:
            return
    elif manifest.get("disabled") is True:
        return
    schema = str(manifest.get("$schema", ""))
    extra = (
        []
        if schema.startswith("https://agent-plugins.org/")
        else _as_list(manifest.get("skills"))
    )
    plugin_name = str(manifest.get("name") or plugin_dir.name)
    source = f"plugin:{plugin_name}"
    for root in [plugin_dir / "skills", *(plugin_dir / p for p in extra)]:
        yield from _scan_agy_skills_root(root, source)


def _scan_agy_plugins_dir(
    plugins_dir: Path, enabled_map: dict[Path, bool]
) -> Iterator[Skill]:
    """Yield skills from every enabled Antigravity plugin inside plugins_dir."""
    if not plugins_dir.is_dir():
        return
    try:
        children = sorted(p for p in plugins_dir.iterdir() if p.is_dir())
    except OSError:
        return
    for plugin_dir in children:
        yield from _scan_agy_plugin(plugin_dir, enabled_map)


def _agy_index_inputs(project: Path) -> tuple[list[Path], list[Path], list[Path]]:
    """Collect Antigravity skill/plugin JSON config paths and their expansions."""
    repo_root, ws_dots = _agy_workspace_roots(project)
    touched: list[Path] = []
    ws_skill_dirs: list[Path] = []
    ws_plugin_dirs: list[Path] = []
    for dot in ws_dots:
        touched.extend(
            [
                dot / "skills",
                dot / "skills.json",
                dot / "plugins",
                dot / "plugins.json",
                dot / "hooks.json",
            ]
        )
        t_s, s_dirs = _expand_agy_json_config(
            dot / "skills.json", dot.parent, repo_root
        )
        t_p, p_dirs = _expand_agy_json_config(
            dot / "plugins.json", dot.parent, repo_root
        )
        touched.extend(t_s)
        touched.extend(t_p)
        ws_skill_dirs.extend(s_dirs)
        ws_plugin_dirs.extend(p_dirs)
    gcfg = gemini_config_dir()
    cli_skills = gemini_dir() / "antigravity-cli" / "skills"
    touched.extend(
        [
            gcfg / "skills",
            gcfg / "skills.json",
            gcfg / "plugins",
            gcfg / "plugins.json",
            gcfg / "hooks.json",
            gcfg / "config.json",
            cli_skills,
        ]
    )
    gt_s, global_skill_dirs = _expand_agy_json_config(
        gcfg / "skills.json", gcfg, repo_root
    )
    gt_p, global_plugin_dirs = _expand_agy_json_config(
        gcfg / "plugins.json", gcfg, repo_root
    )
    touched.extend(gt_s)
    touched.extend(gt_p)
    for dot in ws_dots:
        plugins_dir = dot / "plugins"
        if plugins_dir.is_dir():
            touched.extend(sorted(p for p in plugins_dir.iterdir() if p.is_dir()))
    if (gcfg / "plugins").is_dir():
        touched.extend(sorted(p for p in (gcfg / "plugins").iterdir() if p.is_dir()))
    touched.extend(ws_skill_dirs)
    touched.extend(ws_plugin_dirs)
    touched.extend(global_skill_dirs)
    touched.extend(global_plugin_dirs)
    return (
        touched,
        ws_skill_dirs + global_skill_dirs,
        ws_plugin_dirs + global_plugin_dirs,
    )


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


def fingerprint(project: Path, host: str = "claude") -> str:
    """Hash the mtimes of everything the index is built from."""
    if host == "agy":
        paths = [
            *_agy_index_inputs(project)[0],
            home_dir(host) / "extra-skills.json",
            home_dir(host) / "overrides.json",
        ]
    else:
        paths = [
            *plugin_installs()[0],
            *settings_files(project, host).values(),
            claude_config_dir() / "skills",
            claude_config_dir() / "commands",
            project / ".claude" / "skills",
            project / ".claude" / "commands",
            home_dir(host) / "extra-skills.json",
            home_dir(host) / "overrides.json",
        ]
    stamps = []
    for path in paths:
        try:
            stamps.append(f"{path}:{path.stat().st_mtime_ns}")
        except OSError:
            stamps.append(f"{path}:-")
    return hashlib.sha256("|".join(stamps).encode()).hexdigest()[:16]


def index_path(project: Path, host: str | None = None) -> Path:
    """Return the cache file holding the index of one workspace."""
    digest = hashlib.sha256(str(project).encode()).hexdigest()[:12]
    return home_dir(host) / f"index-{digest}.json"


def build_index(
    project: Path, host: str = "claude", in_hook: bool = False
) -> dict:
    """Scan every installed skill and write the compact directory for a workspace."""
    found: dict[str, Skill] = {}
    if host == "agy":
        repo_root, ws_dots = _agy_workspace_roots(project)
        enabled_map = _agy_cli_enabled_plugins(run=None if not in_hook else False)
        sources: list[Iterator[Skill]] = []
        for dot in ws_dots:
            sources.append(_scan_agy_skills_root(dot / "skills", "project"))
            _, s_dirs = _expand_agy_json_config(
                dot / "skills.json", dot.parent, repo_root
            )
            for s_dir in s_dirs:
                sources.append(_scan_agy_skill_dir(s_dir, "project"))
            sources.append(_scan_agy_plugins_dir(dot / "plugins", enabled_map))
            _, p_dirs = _expand_agy_json_config(
                dot / "plugins.json", dot.parent, repo_root
            )
            for p_dir in p_dirs:
                sources.append(_scan_agy_plugin(p_dir, enabled_map))
        gcfg = gemini_config_dir()
        sources.append(_scan_agy_skills_root(gcfg / "skills", "personal"))
        sources.append(
            _scan_agy_skills_root(
                gemini_dir() / "antigravity-cli" / "skills", "personal"
            )
        )
        sources.append(_scan_agy_plugins_dir(gcfg / "plugins", enabled_map))
        _, gs_dirs = _expand_agy_json_config(gcfg / "skills.json", gcfg, repo_root)
        for s_dir in gs_dirs:
            sources.append(_scan_agy_skill_dir(s_dir, "personal"))
        _, gp_dirs = _expand_agy_json_config(gcfg / "plugins.json", gcfg, repo_root)
        for p_dir in gp_dirs:
            sources.append(_scan_agy_plugin(p_dir, enabled_map))
    else:
        sources = [
            scan_tree(project / ".claude", "", "project", [], []),
            scan_tree(claude_config_dir(), "", "personal", [], []),
            scan_plugins(project),
        ]
    for source in sources:
        for skill in source:
            found.setdefault(skill.name, skill)
    state_dir = home_dir(host)
    extras = read_json(state_dir / "extra-skills.json")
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
    overrides = read_json(state_dir / "overrides.json")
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
        "host": host,
        "project": str(project),
        "built_at": int(time.time()),
        "fingerprint": fingerprint(project, host),
        "groups": partition(skills),
        "skills": [asdict(s) for s in skills],
    }
    state_dir.mkdir(parents=True, exist_ok=True)
    write_atomic(index_path(project, host), json.dumps(index, ensure_ascii=False))
    return index


def load_index(
    project: Path, host: str = "claude", in_hook: bool = False
) -> dict:
    """Return the cached index, rebuilding it when its inputs changed."""
    cached = read_json(index_path(project, host))
    if (
        isinstance(cached, dict)
        and cached.get("version") == INDEX_VERSION
        and cached.get("host") == host
        and cached.get("fingerprint") == fingerprint(project, host)
    ):
        return cached
    return build_index(project, host, in_hook=in_hook)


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


def resolve_provider(name: str | None = None) -> Provider:
    """Return the provider to call.

    A name (the argument, else SKILL_ROUTER_PROVIDER) wins. Without one, the first
    provider whose API key is set is used, and the first provider when none is;
    a provider marked `by_name` is used only when it is named.
    """
    name = (name or os.environ.get("SKILL_ROUTER_PROVIDER") or "").strip().lower()
    if name:
        if name not in PROVIDERS:
            *rest, last = PROVIDERS
            raise JevError(
                f"unknown provider {name[:32]!r}, expected {', '.join(rest)} or {last}"
            )
        return PROVIDERS[name]
    known = [p for p in PROVIDERS.values() if not p.by_name]
    return next((p for p in known if p.api_key()), known[0])


def check_model(name: str) -> str:
    """Return a model name that can be sent and written into a hook command."""
    name = name.strip()
    if (
        not name
        or name.startswith("-")
        or len(name) > MODEL_CHARS
        or any(c.isspace() or not c.isprintable() for c in name)
    ):
        raise JevError(f"invalid model name {name[:32]!r}")
    return name


def resolve_model(provider: Provider, name: str | None = None) -> str:
    """Return the model to ask at a provider.

    A name (the argument) wins, then the provider's own variable, then
    SKILL_ROUTER_MODEL for a provider that serves Jev, then the provider's
    default. The providers spell the same version differently, which is why each
    has a variable of its own; SKILL_ROUTER_MODEL names a Jev version, which a
    provider without Jev would reject on every route.
    """
    generic = os.environ.get("SKILL_ROUTER_MODEL") if provider.jev else None
    return check_model(
        name or os.environ.get(provider.model_env) or generic or provider.default_model
    )


def printable(text: str) -> str:
    """Collapse whitespace and drop the characters a terminal would act on."""
    return "".join(c for c in collapse(text) if c.isprintable())


def error_message(body: object, secret: str) -> str:
    """Return the one-line message of an error body, or '' when it has none.

    OpenRouter and Gemini report `{"error": {"message": ...}}`; TypeSafe reports
    `detail` as a string or as an object with a `message`. Nothing else of the
    body is kept.
    The message is printed, so an echo of the API key is blanked and characters
    that could drive a terminal are dropped.
    """
    if not isinstance(body, dict):
        return ""
    holder = body.get("error") or body.get("detail")
    text = holder.get("message") if isinstance(holder, dict) else holder
    if not isinstance(text, str):
        return ""
    return one_line(printable(text).replace(secret, "[redacted]"), ERROR_CHARS)


def _price(per_token: object) -> str:
    if isinstance(per_token, bool) or not isinstance(per_token, (str, int, float)):
        return ""
    try:
        amount = float(per_token) * 1_000_000
    except (ValueError, OverflowError):
        return ""
    if not math.isfinite(amount) or amount < 0:
        return ""
    return "free" if amount == 0 else f"${amount:g} per Mtok"


def model_rows(body: object) -> list[tuple[str, str]] | None:
    """Read a model listing in any provider's shape as (name, note) pairs.

    TypeSafe lists `models`, each with a name, a release date and a description.
    OpenRouter lists `data`, each with an id, a display name, a price per input
    token and the APIs that serve it; a model no Decisions API serves cannot answer
    the router's questions and is left out. Gemini lists `models`, each with a
    `models/`-prefixed name, a display name, a version and, for most, the methods
    it supports; only those with `createDecision` can answer. None when the body is
    none of these shapes.
    """
    if not isinstance(body, dict):
        return None
    items = body.get("models")
    if not isinstance(items, list):
        items = body.get("data")
    if not isinstance(items, list):
        return None
    rows: list[tuple[str, str]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("id"), str):
            apis = item.get("endpoints")
            if isinstance(apis, list) and not any(
                str(api).endswith("/decisions") for api in apis
            ):
                continue
            pricing = item.get("pricing")
            price = _price(pricing.get("prompt") if isinstance(pricing, dict) else None)
            notes = [str(item.get("name") or ""), price]
            name = item["id"]
        elif isinstance(item.get("name"), str) and item["name"].startswith("models/"):
            # Some of Google's entries list no methods at all; those serve no
            # decisions either.
            methods = item.get("supportedGenerationMethods")
            if not isinstance(methods, list) or "createDecision" not in methods:
                continue
            notes = [str(item.get(k) or "") for k in ("displayName", "version")]
            name = item["name"].removeprefix("models/")
        elif isinstance(item.get("name"), str):
            notes = [str(item.get(k) or "") for k in ("release_date", "description")]
            name = item["name"]
        else:
            continue
        note = "; ".join(printable(part) for part in notes if part)
        rows.append((printable(name), one_line(note)))
    return sorted(rows)


def _total(values: list[object]) -> float | None:
    """Add up the finite numbers in `values`; None when there is no usable sum."""
    amounts = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        try:
            amount = float(value)
        except OverflowError:
            continue
        if math.isfinite(amount):
            amounts.append(amount)
    total = sum(amounts)
    return total if amounts and math.isfinite(total) else None


def usage_totals(bodies: list[dict]) -> dict:
    """Sum the input tokens of some responses, and their cost where one is given.

    OpenRouter adds `usage.cost` in USD to every response; TypeSafe does not. A
    figure that is not a finite number is left out: the totals are reporting, and
    must not turn a decided route into a fallback.
    """
    usages = [b["usage"] for b in bodies if isinstance(b.get("usage"), dict)]
    tokens = _total([u.get("input_tokens") for u in usages])
    cost = _total([u.get("cost") for u in usages])
    totals: dict = {"tokens": int(tokens or 0)}
    if cost is not None:
        totals["cost"] = round(cost, 9)
    return totals


def gemini_request(
    model: str, state: dict, questions: dict
) -> tuple[dict, dict[str, str]]:
    """Translate a System One request into Gemini's Decisions API format.

    Returns the payload and the map from each sent question key to the router's
    own key. The differences the translation covers:

    - the state goes in `input`, as one text block holding its JSON, so the
      questions can still refer to `request` by key;
    - question keys must match `[A-Za-z0-9_-]{1,64}`, which `gate::<name>` and
      `fits::<skill>` do not, so each question is sent as `q<position>`;
    - a noul's criteria are `true_description` and `false_description`;
    - a choice option without a description is sent with "", not null.
    """
    sent: dict[str, dict] = {}
    keys: dict[str, str] = {}
    for position, (key, question) in enumerate(questions.items()):
        wire_key = f"q{position}"
        keys[wire_key] = key
        out = {"type": question["type"], "instructions": question["instructions"]}
        criteria = question.get("criteria")
        if question["type"] == "noul" and criteria:
            out["criteria"] = {
                "true_description": criteria["true"],
                "false_description": criteria["false"],
            }
        elif question["type"] != "noul" and criteria is not None:
            out["criteria"] = {k: v or "" for k, v in criteria.items()}
        sent[wire_key] = out
    text = json.dumps(state, ensure_ascii=False) + "\n"
    payload = {
        "model": model,
        "input": [{"type": "text", "text": text}],
        "questions": sent,
    }
    return payload, keys


def gemini_response(body: object, keys: dict[str, str]) -> object:
    """Translate a Decisions API response back into the System One shape.

    Answers return under the router's own keys, and `usage.total_input_tokens`
    becomes `usage.input_tokens`. Gemini names no model in its response, so the
    result reports only the model that was asked for. A body of another shape is
    returned unchanged for the caller to reject.
    """
    if not isinstance(body, dict) or not isinstance(body.get("answers"), dict):
        return body
    answers = {keys[k]: v for k, v in body["answers"].items() if k in keys}
    usage = body.get("usage")
    tokens = usage.get("total_input_tokens") if isinstance(usage, dict) else None
    return {"answers": answers, "usage": {"input_tokens": tokens}}


class Jev:
    """A keep-alive connection to a System One endpoint, bounded by a deadline.

    The verification request reuses the connection the ranking request opened,
    which saves a second TLS handshake on every route.
    """

    def __init__(
        self, deadline: float, provider: Provider, model: str, key: str | None = None
    ) -> None:
        self.deadline = deadline
        self.provider = provider
        self.model = model
        # A route fetches the credential once and hands it to every client, so a
        # token command runs once per route, not once per parallel request.
        self.key = key
        self.conn: http.client.HTTPConnection | None = None

    def close(self) -> None:
        """Drop the connection, if one is open."""
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def endpoint(self) -> SplitResult:
        """Return the System One URL, which SKILL_ROUTER_ENDPOINT replaces."""
        return self.provider.url()

    def ask(self, state: dict, questions: dict) -> dict:
        """Send one System One request and return the parsed response body.

        A Gemini provider gets the request in its own format, and its response
        is translated back, so every caller sees System One answers.
        """
        if self.provider.wire == "gemini":
            payload, keys = gemini_request(self.model, state, questions)
            body, detail = self._exchange("POST", self.endpoint(), payload)
            body = gemini_response(body, keys)
        else:
            payload = {"model": self.model, "state": state, "questions": questions}
            body, detail = self._exchange("POST", self.endpoint(), payload)
        if not isinstance(body, dict) or not isinstance(body.get("answers"), dict):
            raise JevError("response has no answers", detail)
        return body

    def models(self) -> list[tuple[str, str]]:
        """Return the provider's models as (name, one-line note) pairs.

        The list lives next to the System One endpoint, at `models` in place of
        the last path segment, and keeps a query string the endpoint carries. A
        provider with a fixed list is not asked.
        """
        if self.provider.static_models:
            return sorted(self.provider.static_models)
        url = self.endpoint()
        queries = [q for q in (url.query, self.provider.models_query) if q]
        url = url._replace(
            path=url.path.rstrip("/").rsplit("/", 1)[0] + "/models",
            query="&".join(queries),
        )
        body, detail = self._exchange("GET", url, None)
        rows = model_rows(body)
        if rows is None:
            raise JevError("response has no models", detail)
        return rows

    def _exchange(
        self, method: str, url: SplitResult, payload: dict | None
    ) -> tuple[object, str]:
        """Send one request with the provider's key.

        Returns the JSON body of a 200 response and the provider's message in it,
        if any. A redirect is an error, so the key reaches no host but `url`'s.
        """
        if self.key is None:
            self.key = self.provider.credential(self.deadline)
        key = self.key
        factory = (
            http.client.HTTPSConnection
            if url.scheme == "https"
            else http.client.HTTPConnection
        )
        target = (url.path or "/") + (f"?{url.query}" if url.query else "")
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {
            **self.provider.auth_headers(key),
            "Content-Type": "application/json",
        }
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
                self.conn.request(method, target, data, headers)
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
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            body = None
        detail = error_message(body, key)
        if response.status != 200:
            raise JevError(f"http {response.status}", detail)
        if body is None:
            raise JevError("response is not JSON")
        return body, detail


def choice_question(instructions: str, criteria: dict) -> dict[str, dict]:
    """Return a `which` Choice over `criteria`, or nothing for fewer than two.

    A Choice of one option has only one answer, and Gemini's Decisions API
    rejects it; `choice_probabilities` supplies that answer instead.
    """
    if len(criteria) < 2:
        return {}
    return {
        "which": {"type": "choice", "instructions": instructions, "criteria": criteria}
    }


def choice_probabilities(answers: dict, names: list[str]) -> dict[str, float]:
    """Return the `which` probabilities, or certainty for a group of one."""
    if "which" not in answers and len(names) < 2:
        return dict.fromkeys(names, 1.0)
    return {n: float(p) for n, p in answers["which"]["probabilities"].items()}


def rank_questions(names: list[str], by_name: dict[str, dict], gate: bool) -> dict:
    """Build the first request: rank one group, optionally with the gate nouls."""
    questions = choice_question(WHICH, {n: by_name[n]["desc"] or None for n in names})
    if gate:
        for key, text in GATE_QUESTIONS.items():
            questions[f"gate::{key}"] = {"type": "noul", "instructions": text}
        questions["named"] = {"type": "noul", "instructions": NAMED_QUESTION}
    return questions


def verify_questions(names: list[str], by_name: dict[str, dict]) -> dict:
    """Build the second request: re-read the shortlist with each skill's own text."""
    questions = choice_question(
        RERANK,
        {n: collapse(f"{by_name[n]['full']} — {by_name[n]['body']}") for n in names},
    )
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


def _route(request: str, index: dict, clients: list[Jev], use_gate: bool) -> dict:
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
    errors: list[JevError] = []

    def rank(i: int) -> None:
        questions = rank_questions(groups[i], by_name, i == 0)
        if not questions:
            # A group of one skill without the gate has nothing to ask: its
            # skill goes to the verification request as it is.
            answers[i] = {"answers": {}}
            return
        try:
            answers[i] = clients[i].ask(state, questions)
        except JevError as error:
            errors.append(error)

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
        raise errors[0] if errors else JevError("timeout")
    bodies = [a for a in answers if a is not None]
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
    # Every group answered by now, so `bodies` is in the order of `groups`.
    for body, names in zip(bodies, groups):
        probs = choice_probabilities(body["answers"], names)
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
            **usage_totals(bodies),
            "candidates": [{"name": n, "rank": round(p, 3)} for n, p in ranked.items()],
        }
    shortlist = sorted(ranked, key=lambda n: ranked[n], reverse=True)
    second = clients[0].ask(state, verify_questions(shortlist, by_name))
    which = choice_probabilities(second["answers"], shortlist)
    fits = {n: float(second["answers"][f"fits::{n}"]["noul"]) for n in shortlist}
    return {
        **result,
        **decide(which, fits),
        **usage_totals([*bodies, second]),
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


def _unavailable(error: JevError) -> dict:
    result = {
        "decision": "fallback",
        "skill": None,
        "confidence": None,
        "reason": f"jev unavailable ({error})",
    }
    if error.detail:
        result["detail"] = error.detail
    return result


def route(
    request: str,
    index: dict,
    timeout_ms: int | None,
    use_gate: bool = True,
    selection: Selection | None = None,
) -> dict:
    """Route one request; any failure or overrun becomes a fallback result.

    `timeout_ms` None takes the chosen provider's own deadline.
    """
    started = time.monotonic()
    selection = selection or Selection()
    try:
        chosen = resolve_provider(selection.provider)
    except JevError as error:
        return {**_unavailable(error), "ms": 0}
    try:
        model = resolve_model(chosen, selection.model)
    except JevError as error:
        return {**_unavailable(error), "provider": chosen.name, "ms": 0}
    if timeout_ms is None:
        timeout_ms = chosen.timeout_ms
    deadline = started + timeout_ms / 1000
    box: dict = {}

    def run() -> None:
        try:
            # A missing project fails before a token is fetched for nothing.
            chosen.url()
            key = chosen.credential(deadline)
            clients = [Jev(deadline, chosen, model, key) for _ in index["groups"]]
            box["result"] = _route(request, index, clients, use_gate)
        except JevError as error:
            box["error"] = error
        # Whatever an endpoint returns, the route has to end as a fallback: an
        # exception that escaped here would print a traceback from the hook.
        except Exception as error:
            box["error"] = JevError(f"unexpected answer shape: {type(error).__name__}")

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout_ms / 1000)
    result = box.get("result") or _unavailable(box.get("error") or JevError("timeout"))
    result["provider"] = chosen.name
    result["requested_model"] = model
    result["ms"] = int((time.monotonic() - started) * 1000)
    return result


def log_decision(
    mode: str, request: str, result: dict, host: str = "claude"
) -> None:
    """Append one line per decision; the request is stored as a hash, not as text."""
    path = home_dir(host) / "route.jsonl"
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
                "cost",
                "provider",
                "requested_model",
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


def shown_reason(result: dict) -> str:
    """Return the reason of a result with the provider's message, for display."""
    detail = result.get("detail")
    return f"{result['reason']}: {detail}" if detail else result["reason"]


def format_result(result: dict) -> str:
    """Render a routing result as the three lines an agent or a person reads."""
    confidence = result.get("confidence")
    shown = "n/a" if confidence is None else f"{confidence:.0%}"
    if result["decision"] != "load" and result.get("candidate"):
        shown += f" (best candidate: {result['candidate']})"
    return (
        f"skill: {result.get('skill') or 'None'}\nconfidence: {shown}\n"
        f"decision: {result['decision']} ({shown_reason(result)}; "
        f"{result.get('ms', 0)} ms)"
    )


def hook_context(
    result: dict, host: str = "claude", skill_path: str = ""
) -> str:
    """Word the note the automatic mode adds to a turn.

    The note names the model that decided: Jev on a Jev provider, otherwise the
    model that was asked, so a Gemini decision is not reported as Jev's.
    """
    name, pct = result["skill"], f"{result['confidence']:.0%}"
    provider = PROVIDERS.get(str(result.get("provider")))
    label = (
        "Jev"
        if provider is None or provider.jev
        else str(result.get("requested_model") or provider.name)
    )
    if host == "agy":
        action = (
            f"read `{skill_path}` with `read_file`"
            if skill_path
            else "read its `SKILL.md` from Available skills with `read_file`"
        )
    else:
        action = "load it with the Skill tool"
    return (
        f"<skill-router>\n{label} matched this request to the skill `{name}` "
        f"(confidence {pct}). If it directly fits what the user asked for, {action} "
        f'before starting and say so in one short line: '
        f'"Skill: {name} ({label} confidence {pct})". Ignore this if it does not '
        f"fit what the user actually asked for.\n</skill-router>"
    )


def _transcript_allows_routing(transcript_path: object) -> bool:
    """Return False when the latest non-SYSTEM_SDK transcript step is not human."""
    if not isinstance(transcript_path, str) or not transcript_path:
        return True
    path = Path(transcript_path)
    try:
        if not path.is_file():
            return True
        with path.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - TRANSCRIPT_TAIL_BYTES))
            tail = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return True
    for line in reversed(tail.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        source = obj.get("source")
        if source == "SYSTEM_SDK":
            continue
        return source == "USER_EXPLICIT"
    return True


def _skill_path_for(index: dict, skill_name: str | None) -> str:
    if not skill_name:
        return ""
    for skill in index.get("skills", []):
        if isinstance(skill, dict) and skill.get("name") == skill_name:
            return str(skill.get("path") or "")
    return ""


def run_hook(
    stdin_text: str,
    timeout_ms: int | None,
    selection: Selection | None = None,
    host: str = "claude",
) -> str:
    """Handle one UserPromptSubmit or PreInvocation hook event."""
    try:
        event = json.loads(stdin_text)
    except ValueError:
        return "{}" if host == "agy" else ""
    if not isinstance(event, dict):
        return "{}" if host == "agy" else ""
    is_portable_ups = (
        host == "agy" and event.get("hook_event_name") == "UserPromptSubmit"
    )
    is_pre_invocation = event.get("hookEventName") == "PreInvocation" or (
        host == "agy" and not is_portable_ups
    )
    if is_pre_invocation:
        inv = event.get("invocationNum", 0)
        if isinstance(inv, bool) or not isinstance(inv, int) or inv != 0:
            return "{}"
        if not _transcript_allows_routing(event.get("transcriptPath")):
            return "{}"
        prompt = str(event.get("lastUserInput", "")).strip()
        if len(prompt) < 12 or prompt[0] in "/!#":
            return "{}"
        ws = event.get("cwd")
        if not (isinstance(ws, str) and ws):
            ws_paths = event.get("workspacePaths")
            ws = (
                ws_paths[0]
                if isinstance(ws_paths, list)
                and ws_paths
                and isinstance(ws_paths[0], str)
                else None
            )
        project = project_dir(ws if isinstance(ws, str) and ws else None, host="agy")
        index = load_index(project, host="agy", in_hook=True)
        result = route(prompt, index, timeout_ms, selection=selection)
        log_decision("auto", prompt, result, host="agy")
        if result["decision"] != "load":
            return "{}"
        skill_path = _skill_path_for(index, result.get("skill"))
        return json.dumps(
            {
                "injectSteps": [
                    {
                        "systemMessage": {
                            "systemMessage": hook_context(
                                result, host="agy", skill_path=skill_path
                            )
                        }
                    }
                ]
            },
            ensure_ascii=False,
        )
    if is_portable_ups:
        prompt = str(event.get("prompt", "")).strip()
        if len(prompt) < 12 or prompt[0] in "/!#":
            return ""
        ws = event.get("cwd")
        project = project_dir(ws if isinstance(ws, str) and ws else None, host="agy")
        index = load_index(project, host="agy", in_hook=True)
        result = route(prompt, index, timeout_ms, selection=selection)
        log_decision("auto", prompt, result, host="agy")
        if result["decision"] != "load":
            return ""
        skill_path = _skill_path_for(index, result.get("skill"))
        return json.dumps(
            {
                "additional_context": hook_context(
                    result, host="agy", skill_path=skill_path
                )
            },
            ensure_ascii=False,
        )
    prompt = str(event.get("prompt", "")).strip()
    if event.get("source") in SKIPPED_SOURCES or len(prompt) < 12 or prompt[0] in "/!#":
        return ""
    project = project_dir(
        event.get("cwd") if not os.environ.get("CLAUDE_PROJECT_DIR") else None,
        host=host,
    )
    result = route(
        prompt, load_index(project, host=host), timeout_ms, selection=selection
    )
    log_decision("auto", prompt, result, host=host)
    if result["decision"] != "load":
        return ""
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": hook_context(result, host=host),
            }
        }
    )


def installed_script(host: str = "claude") -> Path:
    """Return the stable copy of this script that the hook points at."""
    return home_dir(host) / "skill_router.py"


def install(host: str = "claude") -> Path:
    """Copy this script to the state directory so its path survives skill updates."""
    target, source = installed_script(host), Path(__file__).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    if source != target.resolve() and (
        not target.exists() or target.read_bytes() != source.read_bytes()
    ):
        shutil.copyfile(source, target)
        os.chmod(target, 0o755)
    return target


def hook_command(selection: Selection | None = None, host: str = "claude") -> str:
    """Return the shell command registered for the prompt hook.

    A provider and a model named here are pinned in the command, so the hook does
    not depend on the environment of the process that runs it.
    """
    # The python3 on PATH is a stable link; sys.executable can be a versioned path
    # that disappears on the next interpreter upgrade.
    python = shutil.which("python3") or sys.executable
    selection = selection or Selection()
    words = [python, str(installed_script(host))]
    if host == "agy":
        words.append("--host=agy")
    if selection.provider:
        words.append(f"--provider={selection.provider}")
    if selection.model:
        words.append(f"--model={selection.model}")
    return " ".join(shlex.quote(word) for word in [*words, "hook"])


def _is_router_handler(handler: object) -> bool:
    return (
        isinstance(handler, dict)
        and "skill_router.py" in str(handler.get("command", ""))
        and str(handler.get("command", "")).rstrip().endswith(" hook")
    )


def _is_router_entry(entry: object) -> bool:
    hooks = entry.get("hooks", []) if isinstance(entry, dict) else []
    return any(_is_router_handler(h) for h in hooks)


def auto_enabled(path: Path, host: str = "claude") -> bool:
    """Report whether a settings or hooks file registers the router hook."""
    data = read_json(path)
    if not isinstance(data, dict):
        return False
    if host == "agy":
        for spec in data.values():
            if not isinstance(spec, dict) or spec.get("enabled") is False:
                continue
            handlers = spec.get("PreInvocation", [])
            if isinstance(handlers, list) and any(
                _is_router_handler(h) for h in handlers
            ):
                return True
        return False
    entries = (
        data.get("hooks", {}).get("UserPromptSubmit", [])
        if isinstance(data.get("hooks"), dict)
        else []
    )
    return any(_is_router_entry(e) for e in entries)


def set_auto(
    path: Path,
    enable: bool,
    selection: Selection | None = None,
    host: str = "claude",
) -> bool:
    """Add or remove the router hook in one settings/hooks file; True if changed."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError as error:
        event_name = "PreInvocation" if host == "agy" else "UserPromptSubmit"
        raise SystemExit(
            f"{path} is not strict JSON ({error}); edit it by hand: add "
            f"a {event_name} command hook running: {hook_command(selection, host)}"
        ) from error
    if not isinstance(data, dict):
        raise SystemExit(f"{path} does not hold a JSON object")
    if host == "agy":
        for group_name in list(data):
            spec = data[group_name]
            if not isinstance(spec, dict):
                continue
            handlers = spec.get("PreInvocation")
            if not isinstance(handlers, list):
                continue
            kept = [h for h in handlers if not _is_router_handler(h)]
            if kept:
                spec["PreInvocation"] = kept
            else:
                spec.pop("PreInvocation", None)
            if not spec:
                del data[group_name]
        if enable:
            data["skill-router"] = {
                "PreInvocation": [
                    {
                        "type": "command",
                        "command": hook_command(selection, host="agy"),
                        "timeout": HOOK_TIMEOUT_SECONDS,
                    }
                ]
            }
    else:
        hooks = data.setdefault("hooks", {})
        entries = [
            e for e in hooks.get("UserPromptSubmit", []) if not _is_router_entry(e)
        ]
        if enable:
            entries.append(
                {
                    "hooks": [
                        {
                            "type": "command",
                            "command": hook_command(selection, host="claude"),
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
                f"\nCase {i} ({verdict}): {shown_reason(result)}; "
                f"gate {result.get('gate')}"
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
    costs = [r["cost"] for r in results if r.get("cost") is not None]
    if costs:
        summary += f"; cost ${sum(costs):.6f}"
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


def status_lines(selection: Selection) -> list[str]:
    """Describe the provider, model and key this environment selects."""
    try:
        chosen = resolve_provider(selection.provider)
    except JevError as error:
        return [f"provider: {error}"]
    try:
        model = resolve_model(chosen, selection.model)
    except JevError as error:
        model = str(error)
    lines = [f"provider: {chosen.name}", f"model: {model}"]
    if chosen.project_envs:
        project = chosen.project()
        if project is None:
            lines.append(f"project: MISSING ({' or '.join(chosen.project_envs)})")
        else:
            usable = PROJECT_SHAPE.fullmatch(project[0]) is not None
            lines.append(
                f"project: {printable(project[0])[:64]} ({project[1]}"
                f"{'' if usable else '; NOT a project ID or number'})"
            )
    found = chosen.api_key()
    if found:
        lines.append(f"api key: present ({found[1]})")
    elif chosen.token_command:
        # The command is not run here: status reports what a route would use
        # without fetching a credential.
        program = chosen.token_command[0]
        lines.append(
            f"api key: from `{' '.join(chosen.token_command)}` "
            f"({chosen.key_names()} not set; "
            f"{program} {'found' if shutil.which(program) else 'NOT on PATH'})"
        )
    else:
        lines.append(f"api key: MISSING ({chosen.key_names()})")
    return lines


def list_models(selection: Selection, timeout_ms: int) -> str:
    """Fetch and render the models of the selected provider."""
    chosen = resolve_provider(selection.provider)
    # Listing asks no model, so an unusable name is reported, not fatal: the list
    # is what the caller needs in order to pick a usable one.
    try:
        selected = resolve_model(chosen, selection.model)
    except JevError as error:
        selected = str(error)
    client = Jev(time.monotonic() + timeout_ms / 1000, chosen, chosen.default_model)
    try:
        rows = client.models()
    finally:
        client.close()
    width = max((len(name) for name, _ in rows), default=0)
    return "\n".join(
        [f"provider: {chosen.name}; selected model: {selected}"]
        + [f"{name.ljust(width)}  {note}".rstrip() for name, note in rows]
    )


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface."""
    parser = argparse.ArgumentParser(prog="skill_router.py", description=__doc__)
    parser.add_argument(
        "--host",
        metavar="{" + ",".join(HOSTS) + "}",
        help="agent host whose skills, hooks and state dir apply (default: "
        "SKILL_ROUTER_HOST, else detected from install path or session env)",
    )
    parser.add_argument("--project", help="workspace directory (default: current)")
    env_timeout = os.environ.get("SKILL_ROUTER_TIMEOUT_MS")
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=int(env_timeout) if env_timeout else None,
        help="deadline for one route (default: SKILL_ROUTER_TIMEOUT_MS, else "
        f"{VERTEX_TIMEOUT_MS} on vertex and {DEFAULT_TIMEOUT_MS} elsewhere)",
    )
    parser.add_argument(
        "--provider",
        metavar="{" + ",".join(PROVIDERS) + "}",
        help="who answers the questions (default: SKILL_ROUTER_PROVIDER, else the "
        "first of typesafe and openrouter whose API key is set; gemini and "
        "vertex are used only when named)",
    )
    parser.add_argument(
        "--model",
        metavar="NAME",
        help="model to ask (default: SKILL_ROUTER_<PROVIDER>_MODEL, else "
        f"SKILL_ROUTER_MODEL for a Jev provider, else {DEFAULT_MODEL}, or "
        f"{GEMINI_DEFAULT_MODEL} on gemini, {VERTEX_DEFAULT_MODEL} on vertex); "
        "`models` lists the names",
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
    sub.add_parser("models", help="list the models of the selected provider")
    sub.add_parser("hook", help="hook entry point (UserPromptSubmit / PreInvocation)")
    args = parser.parse_args(argv)
    # Before Python 3.12 argparse stores a list for a value that is exactly "--".
    explicit_host = args.host.strip() if isinstance(args.host, str) else ""
    provider = args.provider.strip() if isinstance(args.provider, str) else ""
    model = args.model if isinstance(args.model, str) else None
    selection = Selection(provider or None, model)

    # The names are checked here, not by argparse: a usage error exits with status
    # 2, which a prompt hook reports by blocking the prompt. The hook routes with
    # whatever names it was given and falls back when one is unusable. Every
    # other command works with the names as they will be sent.
    if args.command != "hook":
        try:
            host = resolve_host(explicit_host or None)
            selection = Selection(
                resolve_provider(provider).name if provider else None,
                check_model(model) if model is not None else None,
            )
        except JevError as error:
            parser.error(str(error))
        if args.command == "auto" and host == "agy" and args.scope == "local":
            parser.error(
                "--scope local is not supported on agy; use --scope project or "
                "--scope user"
            )
    if args.command == "hook":
        stdin_text = sys.stdin.read()
        try:
            host = resolve_host(explicit_host or None)
        except JevError:
            try:
                parsed = json.loads(stdin_text)
            except ValueError:
                parsed = None
            if isinstance(parsed, dict) and (
                parsed.get("hookEventName") == "PreInvocation"
            ):
                print("{}", flush=True)
            os._exit(0)
        output = run_hook(stdin_text, args.timeout_ms, selection, host=host)
        if output:
            print(output, flush=True)
        os._exit(0)
    project = project_dir(args.project, host=host)
    if args.command == "setup":
        print(f"installed: {install(host)}")
        print(f"index: {describe_index(build_index(project, host=host))}")
        cases_file = home_dir(host) / "validation-cases.json"
        load_cases(cases_file)
        print(f"validation cases: {cases_file}")
        args.command, args.state = "auto", "status"
    if args.command == "index":
        print(describe_index(build_index(project, host=host)))
    elif args.command == "list":
        for skill in load_index(project, host=host)["skills"]:
            if not args.domain or skill["domain"] == args.domain:
                print(f"{skill['name']} [{skill['domain']}]: {skill['desc']}")
    elif args.command == "route":
        result = route(
            args.request,
            load_index(project, host=host),
            args.timeout_ms,
            selection=selection,
        )
        log_decision("manual", args.request, result, host=host)
        print(
            json.dumps(result, ensure_ascii=False)
            if args.json
            else format_result(result)
        )
        if args.explain and not args.json:
            # The model name comes from the response, so it is cleaned like
            # every other text a provider sends before it reaches the terminal.
            served = [
                f"{k}: {printable(str(result[k]))}"
                for k in ("provider", "model")
                if result.get(k)
            ]
            requested = result.get("requested_model")
            if requested and requested != result.get("model"):
                served.append(f"requested: {requested}")
            if result.get("cost") is not None:
                served.append(f"cost: ${result['cost']:.6f}")
            if served:
                print("; ".join(served))
            print(f"gate: {result.get('gate')}")
            for candidate in result.get("candidates", []):
                print(f"  {candidate}")
    elif args.command == "validate":
        index = load_index(project, host=host)
        cases = load_cases(
            Path(args.cases)
            if args.cases
            else home_dir(host) / "validation-cases.json"
        )
        results = [
            route(c["request"], index, args.timeout_ms, selection=selection)
            for c in cases
        ]
        print(validation_report(cases, results, index))
    elif args.command == "models":
        try:
            print(list_models(selection, max(args.timeout_ms or 0, MODELS_TIMEOUT_MS)))
        except JevError as error:
            detail = f": {error.detail}" if error.detail else ""
            raise SystemExit(f"cannot list models ({error}){detail}") from error
    elif args.command == "auto":
        files = settings_files(project, host=host)
        default_scope = "project" if host == "agy" else "local"
        if args.state != "status":
            enable = args.state == "on"
            pin = selection
            if enable and pin.model and not pin.provider:
                # A model name is spelled per provider, so a hook that pins one
                # must not be left to pick another provider from its environment.
                try:
                    pin = Selection(resolve_provider().name, pin.model)
                except JevError as error:
                    parser.error(str(error))
            if enable:
                install(host)
            # "on" writes one scope (default_scope unless named); "off" without
            # a scope clears every scope, so one command always stops routing.
            scopes = (
                [args.scope or default_scope] if args.scope or enable else list(files)
            )
            for scope in scopes:
                changed = set_auto(files[scope], enable, pin, host=host)
                if changed or args.scope or enable:
                    pinned = "".join(
                        f", {kind} pinned to {value}"
                        for kind, value in (
                            ("provider", pin.provider),
                            ("model", pin.model),
                        )
                        if enable and value
                    )
                    print(
                        f"automatic routing {args.state} in {files[scope]} "
                        f"({'updated' if changed else 'already set'}{pinned}); "
                        f"applies to sessions started after this change"
                    )
        active = [
            scope for scope, path in files.items() if auto_enabled(path, host=host)
        ]
        print(f"automatic routing: {'ON: ' + ', '.join(active) if active else 'OFF'}")
        print("\n".join(status_lines(selection)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
