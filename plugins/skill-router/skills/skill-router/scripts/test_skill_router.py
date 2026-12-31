# SPDX-License-Identifier: Apache-2.0
"""Offline tests for skill_router.py.

Run: uv run --with pytest pytest -q scripts/test_skill_router.py

The HTTP tests talk to a local server that speaks the System One wire format, so
the real client code (headers, timeouts, error handling) is what gets exercised.
No request leaves the machine and no API key is read.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

import pytest

import skill_router as js

Responder = Callable[[dict], object]


def write_skill(root: Path, name: str, description: str, extra: str = "") -> None:
    """Create `<root>/<name>/SKILL.md` with a minimal frontmatter."""
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n{extra}---\n\n"
        f"# {name}\n\nBody of {name}.\n",
        encoding="utf-8",
    )


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point every path the script reads at a temporary tree."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("SKILL_ROUTER_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("TYPESAFE_API_KEY", "test-key")
    # A real key or provider choice in the caller's shell must never reach a test.
    for name in (
        "OPENROUTER_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "SKILL_ROUTER_PROVIDER",
        "SKILL_ROUTER_TIMEOUT_MS",
        "SKILL_ROUTER_MODEL",
        "SKILL_ROUTER_TYPESAFE_MODEL",
        "SKILL_ROUTER_OPENROUTER_MODEL",
        "SKILL_ROUTER_GEMINI_MODEL",
        "SKILL_ROUTER_VERTEX_MODEL",
        "SKILL_ROUTER_VERTEX_ACCESS_TOKEN",
        "SKILL_ROUTER_VERTEX_PROJECT",
        "GOOGLE_CLOUD_PROJECT",
        "SKILL_ROUTER_HOST",
        "GEMINI_HOME",
        "ANTIGRAVITY_AGENT",
        "ANTIGRAVITY_CONVERSATION_ID",
        "ANTIGRAVITY_APP_DATA_DIR",
        "CLAUDECODE",
        "CLAUDE_CODE_ENTRYPOINT",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("CLAUDE_CODE_PLUGIN_CACHE_DIR", raising=False)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    (tmp_path / "config").mkdir()
    (tmp_path / "project").mkdir()
    return tmp_path


@pytest.fixture
def library(env: Path) -> Path:
    """Install a personal skill, a project skill, a command and two plugins."""
    config, project = env / "config", env / "project"
    write_skill(config / "skills", "go-tests", "Write table-driven Go unit tests.")
    write_skill(
        config / "skills",
        "hidden-one",
        "Never listed.",
        "disable-model-invocation: true\n",
    )
    write_skill(project / ".claude" / "skills", "go-tests", "Project override wins.")
    (config / "commands").mkdir()
    (config / "commands" / "commit.md").write_text(
        "---\ndescription: Commit the current changes.\n---\nDo it.\n", encoding="utf-8"
    )
    for plugin in ("review", "off"):
        install = env / "plugins" / plugin
        write_skill(install / "skills", "pr", f"Review a pull request ({plugin}).")
        (install / ".claude-plugin").mkdir()
        (install / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": plugin}), encoding="utf-8"
        )
    (config / "plugins").mkdir()
    (config / "plugins" / "installed_plugins.json").write_text(
        json.dumps(
            {
                "plugins": {
                    f"{p}@market": [
                        {"scope": "user", "installPath": str(env / "plugins" / p)}
                    ]
                    for p in ("review", "off")
                }
            }
        ),
        encoding="utf-8",
    )
    (config / "settings.json").write_text(
        json.dumps({"enabledPlugins": {"review@market": True, "off@market": False}}),
        encoding="utf-8",
    )
    return project


@pytest.fixture
def jev(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict]:
    """Serve System One answers from a responder; record every request.

    A responder returns the answers, an HTTP status, or `(status, body)` to send a
    whole response body as written: a document to encode as JSON, or raw text.
    """
    box: dict = {
        "requests": [],
        "headers": [],
        "paths": [],
        "ports": [],
        "close": False,
        "responder": lambda payload: {},
        "models": (404, {"detail": "Not Found"}),
        "gets": [],
        "get_headers": [],
    }

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:  # noqa: N802 (name fixed by http.server)
            box["gets"].append((self.path, self.headers.get("Authorization")))
            box["get_headers"].append(dict(self.headers))
            status, document = box["models"]
            body = json.dumps(document).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:  # noqa: N802 (name fixed by http.server)
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            box["requests"].append(payload)
            box["headers"].append(dict(self.headers))
            box["paths"].append(self.path)
            box["ports"].append(self.client_address[1])
            answer = box["responder"](payload)
            if isinstance(answer, tuple):
                status, document = answer
            else:
                status = answer if isinstance(answer, int) else 200
                document = {
                    "model": "jev-test",
                    "answers": answer,
                    "usage": {"input_tokens": 10, "output_tokens": 1},
                }
            body = document if isinstance(document, str) else json.dumps(document)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body.encode())))
            if box["close"]:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv(
        "SKILL_ROUTER_ENDPOINT",
        f"http://127.0.0.1:{server.server_address[1]}/v1/systemone",
    )
    yield box
    server.shutdown()


def answers_for(top: str, fits: dict[str, float], action: float = 0.9) -> Responder:
    """Build a responder that ranks `top` first and returns the given fits nouls."""

    def respond(payload: dict) -> dict:
        out: dict = {}
        for key, question in payload["questions"].items():
            if question["type"] == "choice":
                names = list(question["criteria"])
                probs = {
                    n: (0.9 if n == top else 0.1 / max(len(names) - 1, 1))
                    for n in names
                }
                out[key] = {
                    "type": "choice",
                    "choice": max(probs, key=probs.get),
                    "confidence": 0.9,
                    "probabilities": probs,
                }
            elif key.startswith("fits::"):
                out[key] = {"type": "noul", "noul": fits.get(key[6:], 0.05)}
            elif key == "gate::prose_suffices":
                out[key] = {"type": "noul", "noul": 1.0 - action}
            else:
                out[key] = {"type": "noul", "noul": action}
        return out

    return respond


def via_openrouter(answers: Responder, cost: float = 0.0000042) -> Responder:
    """Wrap a responder so each response has the fields OpenRouter adds."""

    def respond(payload: dict) -> tuple[int, dict]:
        return 200, {
            "id": "gen-test",
            "provider": "TypeSafe",
            "model": "typesafe/jev-test",
            "answers": answers(payload),
            "usage": {"input_tokens": 100, "output_tokens": 7, "cost": cost},
        }

    return respond


GEMINI_KEY_SHAPE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def header(headers: dict[str, str], name: str) -> str | None:
    """Look a header up by name, ignoring case as HTTP does."""
    return next((v for k, v in headers.items() if k.lower() == name.lower()), None)


def via_gemini(answers: Responder, tokens: int = 50) -> Responder:
    """Serve a System One responder as Google's Decisions API would.

    The request is checked against the Decisions API's rules (question keys,
    `input` content blocks, noul criteria names), turned back into the System
    One questions the responder understands, and the answers are returned under
    the keys that were sent, with Gemini's usage fields and no model name.
    """
    by_text = {text: f"gate::{key}" for key, text in js.GATE_QUESTIONS.items()}
    by_text[js.NAMED_QUESTION] = "named"

    def original_key(question: dict) -> str:
        text = question["instructions"]
        if question["type"] == "choice":
            return "which"
        if text in by_text:
            return by_text[text]
        match = re.match(r"Does the skill '([^']+)'", text)
        assert match, f"unexpected noul: {text}"
        return f"fits::{match.group(1)}"

    def respond(payload: dict) -> tuple[int, object]:
        if "state" in payload:
            return 400, {
                "error": {
                    "message": "Unknown parameter 'state'.",
                    "code": "invalid_request",
                }
            }
        assert set(payload) == {"model", "input", "questions"}
        assert all(block["type"] == "text" for block in payload["input"])
        state = json.loads("".join(block["text"] for block in payload["input"]))
        system_one: dict = {}
        sent_keys: dict[str, str] = {}
        for key, question in payload["questions"].items():
            assert GEMINI_KEY_SHAPE.fullmatch(key), key
            criteria = question.get("criteria")
            if question["type"] == "noul" and criteria is not None:
                assert set(criteria) == {"true_description", "false_description"}
            if question["type"] == "choice":
                assert isinstance(criteria, dict)
                assert 2 <= len(criteria) <= 255, "a Choice takes 2 to 255 options"
                assert all(1 <= len(k) <= 128 for k in criteria)
                assert all(isinstance(v, str) for v in criteria.values())
            mine = original_key(question)
            sent_keys[mine] = key
            system_one[mine] = question
        out = answers(
            {"model": payload["model"], "state": state, "questions": system_one}
        )
        assert isinstance(out, dict)
        return 200, {
            "answers": {sent_keys[k]: v for k, v in out.items()},
            "usage": {
                "total_tokens": tokens,
                "total_input_tokens": tokens,
                "input_tokens_by_modality": [{"modality": "text", "tokens": tokens}],
                "total_output_tokens": 0,
            },
        }

    return respond


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("---\nname: a\ndescription: Plain value.\n---\nBody", "Plain value."),
        ('---\ndescription: "Quoted: with colon"\n---\n', "Quoted: with colon"),
        ("---\ndescription: >\n  Folded\n  block.\nname: a\n---\n", "Folded block."),
        (
            "---\ndescription: First line\n  continues here.\n---\n",
            "First line continues here.",
        ),
        ("no frontmatter", None),
    ],
)
def test_parse_frontmatter_reads_description(text: str, expected: str) -> None:
    meta, _ = js.parse_frontmatter(text)

    assert meta.get("description") == expected


def test_one_line_cuts_at_a_word_boundary() -> None:
    text = "word " * 100

    shortened = js.one_line(text, 40)

    assert len(shortened) <= 40 and shortened.endswith("…") and "  " not in shortened


def test_build_index_names_and_precedence(library: Path) -> None:
    (js.home_dir()).mkdir(parents=True)
    (js.home_dir() / "extra-skills.json").write_text(
        json.dumps([{"name": "code-review", "description": "Review the current diff."}])
    )
    (js.home_dir() / "overrides.json").write_text(
        json.dumps({"commit": "Split work into commits.", "review:pr": None})
    )

    index = js.build_index(library)

    by_name = {s["name"]: s for s in index["skills"]}
    assert sorted(by_name) == ["code-review", "commit", "go-tests"]
    assert by_name["go-tests"]["desc"] == "Project override wins."
    assert by_name["commit"]["desc"] == "Split work into commits."
    assert by_name["code-review"]["source"] == "extra"
    assert index["groups"] == [sorted(by_name)]


def test_plugins_are_found_through_a_registry_outside_the_config_dir(
    library: Path, env: Path
) -> None:
    # The config-dir registry is stale: it names a version that is gone and knows
    # nothing of the plugin installed later. The registry beside the cache does.
    cache_root = env / "share"
    new = cache_root / "cache" / "market" / "late" / "2.0.0"
    write_skill(new / "skills", "fix-ci", "Fix the failing CI checks.")
    old_review = cache_root / "cache" / "market" / "review" / "1.0.0"
    write_skill(
        cache_root / "cache" / "market" / "review" / "1.1.0" / "skills",
        "pr",
        "Review a pull request (new version).",
    )
    (cache_root / "installed_plugins.json").write_text(
        json.dumps(
            {
                "plugins": {
                    "late@market": [
                        {"installPath": str(new), "lastUpdated": "2026-11-01T00:00:00Z"}
                    ]
                }
            }
        )
    )
    config = env / "config"
    (config / "plugins" / "installed_plugins.json").write_text(
        json.dumps(
            {
                "plugins": {
                    "review@market": [
                        {
                            "installPath": str(old_review),
                            "lastUpdated": "2026-01-01T00:00:00Z",
                        }
                    ]
                }
            }
        )
    )
    (config / "settings.json").write_text(
        json.dumps({"enabledPlugins": {"review@market": True, "late@market": True}})
    )

    by_name = {s["name"]: s for s in js.build_index(library)["skills"]}

    assert by_name["late:fix-ci"]["desc"] == "Fix the failing CI checks."
    assert by_name["review:pr"]["desc"] == "Review a pull request (new version)."


def test_index_is_rebuilt_when_a_source_changes(library: Path) -> None:
    first = js.load_index(library)
    time.sleep(0.01)
    write_skill(library / ".claude" / "skills", "new-skill", "Brand new.")

    second = js.load_index(library)

    assert len(second["skills"]) == len(first["skills"]) + 1


def test_partition_respects_the_option_limit() -> None:
    skills = [
        js.Skill(f"s{i}", "d" * 40, "", "", "t", "", "", f"domain{i % 7}")
        for i in range(600)
    ]

    groups = js.partition(skills)

    # Seven domains of 85 or 86 skills: two whole domains fit one Choice, three do not.
    assert len(groups) == 4
    assert all(len(g) <= js.MAX_CHOICE_OPTIONS for g in groups)
    assert sorted(n for g in groups for n in g) == sorted(s.name for s in skills)


def test_partition_respects_the_token_budget() -> None:
    skills = [
        js.Skill(f"s{i}", "d" * 1500, "", "", "t", "", "", "one") for i in range(120)
    ]

    groups = js.partition(skills)

    assert len(groups) > 1
    for group in groups:
        assert len(group) * (js.est_tokens("d" * 1500) + 8) <= js.QUESTION_TOKEN_BUDGET


@pytest.mark.parametrize(
    ("which", "fits", "skill", "confidence"),
    [
        ({"a": 0.6, "b": 0.4}, {"a": 0.9, "b": 0.8}, "a", 0.9),
        ({"a": 0.6, "b": 0.4}, {"a": 0.5, "b": 0.8}, "b", 0.8),
        ({"a": 0.6, "b": 0.4}, {"a": 0.69, "b": 0.2}, None, 0.69),
        ({"a": 0.3, "b": 0.7}, {"a": 0.7, "b": 0.7}, "b", 0.7),
        ({}, {}, None, None),
    ],
)
def test_decide_truth_table(
    which: dict, fits: dict, skill: str, confidence: float
) -> None:
    result = js.decide(which, fits)

    assert (result["skill"], result["confidence"]) == (skill, confidence)
    assert result["decision"] == ("load" if skill else "fallback")


@pytest.mark.parametrize(
    ("gates", "named", "wanted"),
    [
        ({"acts_on_user_system": 0.9, "prose_suffices": 0.1}, 0.0, True),
        ({"acts_on_user_system": 0.1, "prose_suffices": 0.9}, 0.6, True),
        ({"acts_on_user_system": 0.1, "prose_suffices": 0.9}, 0.2, False),
    ],
)
def test_needs_skill(gates: dict, named: float, wanted: bool) -> None:
    assert js.needs_skill(gates, named)[0] is wanted


def test_route_loads_the_verified_winner(library: Path, jev: dict) -> None:
    jev["responder"] = answers_for("review:pr", {"review:pr": 0.91})

    result = js.route(
        "Review PR #482 before I merge it.", js.build_index(library), 2000
    )

    assert (result["decision"], result["skill"], result["confidence"]) == (
        "load",
        "review:pr",
        0.91,
    )
    assert len(jev["requests"]) == 2
    assert jev["ports"][0] == jev["ports"][1], (
        "the second request reuses the connection"
    )
    assert jev["headers"][0]["Authorization"] == "Bearer test-key"
    assert set(jev["requests"][0]["questions"]["which"]["criteria"]) == {
        "commit",
        "go-tests",
        "review:pr",
    }
    assert (
        "Body of pr."
        in jev["requests"][1]["questions"]["which"]["criteria"]["review:pr"]
    )


def test_route_works_when_the_server_closes_each_connection(
    library: Path, jev: dict
) -> None:
    jev["close"] = True
    jev["responder"] = answers_for("review:pr", {"review:pr": 0.91})

    result = js.route(
        "Review PR #482 before I merge it.", js.build_index(library), 2000
    )

    assert result["skill"] == "review:pr" and len(jev["requests"]) == 2
    assert jev["ports"][0] != jev["ports"][1]


def test_route_returns_none_below_the_threshold(library: Path, jev: dict) -> None:
    jev["responder"] = answers_for("commit", {"commit": 0.4})

    result = js.route("Refactor the billing service.", js.build_index(library), 2000)

    assert (result["decision"], result["skill"], result["candidate"]) == (
        "fallback",
        None,
        "commit",
    )


def test_route_stops_after_the_gate(library: Path, jev: dict) -> None:
    jev["responder"] = answers_for("commit", {"commit": 0.99}, action=0.05)

    result = js.route(
        "What is a good itinerary for Kyoto?", js.build_index(library), 2000
    )

    assert result["decision"] == "fallback" and len(jev["requests"]) == 1


def test_route_ranks_every_group_then_verifies_the_leaders(
    library: Path, jev: dict
) -> None:
    index = js.build_index(library)
    index["groups"] = [["commit"], ["go-tests", "review:pr"]]
    jev["responder"] = answers_for("go-tests", {"go-tests": 0.88})

    result = js.route("Write unit tests for the rate limiter.", index, 2000)

    assert result["skill"] == "go-tests" and result["groups"] == 2
    assert len(jev["requests"]) == 3
    gated = [r for r in jev["requests"] if "named" in r["questions"]]
    # The one-skill group carries the gate only: a Choice of one has no answer
    # to give.
    assert len(gated) == 1 and "which" not in gated[0]["questions"]
    assert set(jev["requests"][-1]["questions"]["which"]["criteria"]) == {
        "commit",
        "go-tests",
        "review:pr",
    }


def test_route_falls_back_on_http_error(library: Path, jev: dict) -> None:
    jev["responder"] = lambda payload: 529

    result = js.route(
        "Review PR #482 before I merge it.", js.build_index(library), 2000
    )

    assert result["decision"] == "fallback" and "http 529" in result["reason"]


def test_route_falls_back_at_the_deadline(library: Path, jev: dict) -> None:
    def slow(payload: dict) -> dict:
        time.sleep(1.0)
        return {}

    jev["responder"] = slow
    started = time.monotonic()

    result = js.route("Review PR #482 before I merge it.", js.build_index(library), 200)

    assert result["decision"] == "fallback" and "unavailable" in result["reason"]
    assert time.monotonic() - started < 0.6


def test_route_falls_back_without_an_api_key(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TYPESAFE_API_KEY")

    result = js.route("Review PR #482 before I merge it.", js.build_index(library), 500)

    assert result["decision"] == "fallback" and jev["requests"] == []


@pytest.mark.parametrize(
    ("keys", "configured", "named", "expected"),
    [
        (("TYPESAFE_API_KEY", "OPENROUTER_API_KEY"), None, None, "typesafe"),
        (("OPENROUTER_API_KEY",), None, None, "openrouter"),
        ((), None, None, "typesafe"),
        (("TYPESAFE_API_KEY", "OPENROUTER_API_KEY"), "openrouter", None, "openrouter"),
        (("TYPESAFE_API_KEY",), " OpenRouter ", None, "openrouter"),
        (("OPENROUTER_API_KEY",), "openrouter", "typesafe", "typesafe"),
        (("GEMINI_API_KEY",), None, None, "typesafe"),
        (("GEMINI_API_KEY", "OPENROUTER_API_KEY"), None, None, "openrouter"),
        (("GEMINI_API_KEY",), "Gemini", None, "gemini"),
        ((), "typesafe", "gemini", "gemini"),
    ],
)
def test_resolve_provider(
    env: Path,
    monkeypatch: pytest.MonkeyPatch,
    keys: tuple[str, ...],
    configured: str | None,
    named: str | None,
    expected: str,
) -> None:
    monkeypatch.delenv("TYPESAFE_API_KEY")
    for key in keys:
        monkeypatch.setenv(key, "test-key")
    if configured:
        monkeypatch.setenv("SKILL_ROUTER_PROVIDER", configured)

    assert js.resolve_provider(named).name == expected


def test_route_through_openrouter_sends_the_openrouter_key(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    jev["responder"] = via_openrouter(answers_for("review:pr", {"review:pr": 0.91}))
    request = "Review PR #482 before I merge it."

    result = js.route(
        request, js.build_index(library), 2000, selection=js.Selection("openrouter")
    )
    js.log_decision("manual", request, result)

    assert (result["decision"], result["skill"], result["provider"]) == (
        "load",
        "review:pr",
        "openrouter",
    )
    assert jev["paths"] == ["/v1/systemone"] * 2
    assert [h["Authorization"] for h in jev["headers"]] == [
        "Bearer openrouter-test-key"
    ] * 2, "the TypeSafe key must not be sent to OpenRouter"
    assert (result["model"], result["tokens"]) == ("typesafe/jev-test", 200)
    assert result["cost"] == pytest.approx(0.0000084)
    logged = json.loads((js.home_dir() / "route.jsonl").read_text().splitlines()[-1])
    assert logged["provider"] == "openrouter"
    assert logged["cost"] == pytest.approx(0.0000084)


def test_route_reports_no_cost_when_the_provider_gives_none(
    library: Path, jev: dict
) -> None:
    jev["responder"] = answers_for("review:pr", {"review:pr": 0.91})

    result = js.route(
        "Review PR #482 before I merge it.", js.build_index(library), 2000
    )

    assert result["provider"] == "typesafe" and result["tokens"] == 20
    assert "cost" not in result


def test_route_uses_the_provider_from_the_environment(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    monkeypatch.setenv("SKILL_ROUTER_PROVIDER", "openrouter")
    jev["responder"] = via_openrouter(answers_for("review:pr", {"review:pr": 0.91}))

    result = js.route(
        "Review PR #482 before I merge it.", js.build_index(library), 2000
    )

    assert result["provider"] == "openrouter"
    assert jev["headers"][0]["Authorization"] == "Bearer openrouter-test-key"


def test_route_through_gemini_sends_the_decisions_api_format(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.setenv("SKILL_ROUTER_MODEL", "jev-1.14.0")
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.91}))
    request = "Review PR #482 before I merge it."

    result = js.route(
        request, js.build_index(library), 2000, selection=js.Selection("gemini")
    )
    js.log_decision("manual", request, result)

    assert (result["decision"], result["skill"], result["provider"]) == (
        "load",
        "review:pr",
        "gemini",
    )
    assert result["confidence"] == pytest.approx(0.91)
    assert [r["model"] for r in jev["requests"]] == ["gemini-decision-2"] * 2, (
        "SKILL_ROUTER_MODEL names a Jev version and must not reach Gemini"
    )
    assert [header(h, "x-goog-api-key") for h in jev["headers"]] == [
        "gemini-test-key"
    ] * 2
    assert not any(header(h, "Authorization") for h in jev["headers"])
    sent_state = json.loads(jev["requests"][0]["input"][0]["text"])
    assert sent_state == {"request": request}
    assert (result["model"], result["requested_model"], result["tokens"]) == (
        None,
        "gemini-decision-2",
        100,
    )
    assert "cost" not in result
    logged = json.loads((js.home_dir() / "route.jsonl").read_text().splitlines()[-1])
    assert (logged["provider"], logged["requested_model"]) == (
        "gemini",
        "gemini-decision-2",
    )


def test_route_through_gemini_stops_after_the_gate(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    jev["responder"] = via_gemini(answers_for("review:pr", {}, action=0.05))

    result = js.route(
        "What does git rebase --onto do?",
        js.build_index(library),
        2000,
        selection=js.Selection("gemini"),
    )

    assert result["decision"] == "fallback" and len(jev["requests"]) == 1
    assert result["reason"] == "request does not call for a skill"


def test_route_through_gemini_reports_a_blocked_request(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    jev["responder"] = lambda payload: (
        400,
        {
            "error": {
                "code": "safety",
                "message": "Request blocked due to safety violations "
                "(key gemini-test-key).",
            }
        },
    )

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        2000,
        selection=js.Selection("gemini"),
    )

    assert result["decision"] == "fallback"
    assert result["reason"] == "jev unavailable (http 400)"
    assert result["detail"] == (
        "Request blocked due to safety violations (key [redacted])."
    )


def test_route_through_gemini_needs_a_gemini_or_google_key(
    library: Path, jev: dict
) -> None:
    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        500,
        selection=js.Selection("gemini"),
    )

    assert result["decision"] == "fallback" and jev["requests"] == []
    assert result["reason"] == (
        "jev unavailable (GEMINI_API_KEY or GOOGLE_API_KEY is not set)"
    )


@pytest.mark.parametrize(
    ("keys", "sent", "named"),
    [
        ({"GOOGLE_API_KEY": "google-test-key"}, "google-test-key", "GOOGLE_API_KEY"),
        (
            {"GEMINI_API_KEY": "gemini-test-key", "GOOGLE_API_KEY": "google-test-key"},
            "gemini-test-key",
            "GEMINI_API_KEY",
        ),
        (
            {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": "google-test-key"},
            "google-test-key",
            "GOOGLE_API_KEY",
        ),
    ],
)
def test_route_through_gemini_reads_gemini_api_key_then_google_api_key(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    keys: dict[str, str],
    sent: str,
    named: str,
) -> None:
    for env, value in keys.items():
        monkeypatch.setenv(env, value)
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.91}))

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        2000,
        selection=js.Selection("gemini"),
    )
    js.main(["--project", str(library), "--provider", "gemini", "auto", "status"])

    assert result["decision"] == "load"
    assert [header(h, "x-goog-api-key") for h in jev["headers"]] == [sent] * 2
    assert capsys.readouterr().out.rstrip().endswith(f"api key: present ({named})")


def test_google_api_key_alone_does_not_select_gemini(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TYPESAFE_API_KEY")
    monkeypatch.setenv("GOOGLE_API_KEY", "google-test-key")

    assert js.resolve_provider().name == "typesafe"


def test_gemini_request_renames_what_the_decisions_api_rejects() -> None:
    questions = {
        "which": {
            "type": "choice",
            "instructions": "Which?",
            "criteria": {"a:b": "Does a.", "c": None},
        },
        "gate::acts_on_user_system": {"type": "noul", "instructions": "Acts?"},
        "fits::" + "x" * 80: {
            "type": "noul",
            "instructions": "Fits?",
            "criteria": js.FITS_CRITERIA,
        },
    }

    payload, keys = js.gemini_request("gemini-decision-1", {"request": "r"}, questions)

    assert payload["input"] == [{"type": "text", "text": '{"request": "r"}\n'}]
    assert list(keys.values()) == list(questions)
    assert all(GEMINI_KEY_SHAPE.fullmatch(k) for k in payload["questions"])
    sent = list(payload["questions"].values())
    assert sent[0]["criteria"] == {"a:b": "Does a.", "c": ""}
    assert "criteria" not in sent[1]
    assert sent[2]["criteria"] == {
        "true_description": js.FITS_CRITERIA["true"],
        "false_description": js.FITS_CRITERIA["false"],
    }


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (
            {
                "answers": {
                    "q0": {"type": "noul", "noul": 0.9, "confidence": 0.9},
                    "q9": {"type": "noul", "noul": 0.1, "confidence": 0.9},
                },
                "usage": {"total_input_tokens": 7, "total_output_tokens": 0},
            },
            {
                "answers": {
                    "gate::x": {"type": "noul", "noul": 0.9, "confidence": 0.9}
                },
                "usage": {"input_tokens": 7},
            },
        ),
        (
            {"answers": {}, "usage": "not an object"},
            {"answers": {}, "usage": {"input_tokens": None}},
        ),
        ({"error": {"message": "x"}}, {"error": {"message": "x"}}),
        (["not", "an", "object"], ["not", "an", "object"]),
    ],
)
def test_gemini_response_returns_answers_under_the_router_keys(
    body: object, expected: object
) -> None:
    assert js.gemini_response(body, {"q0": "gate::x"}) == expected


def test_models_lists_the_decision_models_gemini_offers(
    library: Path,
    jev: dict,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    jev["models"] = (
        200,
        {
            "models": [
                {
                    "name": "models/gemini-decision-1",
                    "displayName": "Gemini Decision 1",
                    "version": "gemini-decision-1",
                    "supportedGenerationMethods": ["createDecision"],
                },
                {
                    "name": "models/gemini-decision-2",
                    "displayName": "Gemini Decision 2",
                    "version": "gemini-decision-2",
                    "supportedGenerationMethods": ["createDecision"],
                },
                {
                    "name": "models/genie-4",
                    "displayName": "Genie 4",
                    "description": "Real-time audio-video generation model",
                },
                {
                    "name": "models/gemini-3.8-flash",
                    "displayName": "Gemini 3.8 Flash",
                    "supportedGenerationMethods": ["generateContent", "countTokens"],
                },
            ]
        },
    )

    js.main(["--provider", "gemini", "models"])

    assert capsys.readouterr().out.splitlines() == [
        "provider: gemini; selected model: gemini-decision-2",
        "gemini-decision-1  Gemini Decision 1; gemini-decision-1",
        "gemini-decision-2  Gemini Decision 2; gemini-decision-2",
    ]
    assert [path for path, _ in jev["gets"]] == ["/v1/models?pageSize=1000"]
    assert header(jev["get_headers"][0], "x-goog-api-key") == "gemini-test-key"
    assert header(jev["get_headers"][0], "Authorization") is None


def test_auto_on_pins_gemini_and_its_default_model_is_not_jev(
    library: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    local = js.settings_files(library)["local"]

    js.main(["--project", str(library), "--provider", "gemini", "auto", "on"])
    command = json.loads(local.read_text())["hooks"]["UserPromptSubmit"][0]["hooks"][0][
        "command"
    ]
    out = capsys.readouterr().out
    js.main(["--project", str(library), "auto", "off"])

    assert command.endswith("skill_router.py --provider=gemini hook")
    assert out.rstrip().endswith(
        "provider: gemini\nmodel: gemini-decision-2\n"
        "api key: MISSING (GEMINI_API_KEY or GOOGLE_API_KEY)"
    )


def test_route_through_gemini_never_sends_a_choice_of_one(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    index = js.build_index(library)
    index["groups"] = [["go-tests"], ["commit", "review:pr"]]
    jev["responder"] = via_gemini(answers_for("go-tests", {"go-tests": 0.88}))

    result = js.route(
        "Write unit tests for the rate limiter.",
        index,
        2000,
        selection=js.Selection("gemini"),
    )

    assert (result["decision"], result["skill"]) == ("load", "go-tests")
    assert result["candidates"][0]["rank"] == 1.0
    assert len(jev["requests"]) == 3


def test_route_verifies_a_shortlist_of_one_without_a_choice(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    index = js.build_index(library)
    index["groups"] = [["go-tests"]]
    jev["responder"] = via_gemini(answers_for("go-tests", {"go-tests": 0.88}))

    result = js.route(
        "Write unit tests for the rate limiter.",
        index,
        2000,
        selection=js.Selection("gemini"),
    )

    assert (result["decision"], result["skill"]) == ("load", "go-tests")
    assert [[q["type"] for q in r["questions"].values()] for r in jev["requests"]] == [
        ["noul"] * 4,
        ["noul"],
    ]


@pytest.mark.parametrize(
    "body",
    [
        {},
        [],
        None,
        "not json at all",
        {"answers": None},
        {"answers": {"zz": {"type": "noul", "noul": 0.5}}},
        {"answers": {"q0": {"type": "choice"}}},
        {"answers": {"q1": {"type": "noul", "noul": "high"}}},
    ],
)
def test_route_through_gemini_falls_back_on_a_malformed_answer(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch, body: object
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    jev["responder"] = lambda payload: (200, body)
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        2000,
        selection=js.Selection("gemini"),
    )
    hook_output = js.run_hook(json.dumps(event), 2000, js.Selection("gemini"))

    assert result["decision"] == "fallback"
    assert result["reason"].startswith("jev unavailable (")
    assert hook_output == ""


def test_hook_names_the_gemini_model_that_decided(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.83}))
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    output = json.loads(js.run_hook(json.dumps(event), 2000, js.Selection("gemini")))

    context = output["hookSpecificOutput"]["additionalContext"]
    assert "gemini-decision-2 matched this request" in context
    assert "(gemini-decision-2 confidence 83%)" in context and "Jev" not in context


@pytest.fixture
def gcloud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], Path]:
    """Put a fake `gcloud` first and alone on PATH; return a writer for its body.

    The body is a shell script. Every run appends its arguments to the returned
    file, so a test can count how often a token was fetched. The real gcloud is
    never reachable, so no test can fetch a real token.
    """
    bin_dir = tmp_path / "fake-bin"
    bin_dir.mkdir()
    calls = tmp_path / "gcloud-calls"
    monkeypatch.setenv("PATH", str(bin_dir))

    def write(body: str) -> Path:
        script = bin_dir / "gcloud"
        script.write_text(f'#!/bin/sh\necho "$*" >> "{calls}"\n{body}\n')
        script.chmod(0o755)
        return calls

    return write


def test_route_through_vertex_fetches_one_gcloud_token_per_route(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    gcloud: Callable[[str], Path],
) -> None:
    calls = gcloud("echo ya29.fake-vertex-token")
    monkeypatch.setenv("SKILL_ROUTER_VERTEX_PROJECT", "my-project-1")
    monkeypatch.setenv("SKILL_ROUTER_MODEL", "jev-1.14.0")
    monkeypatch.setenv("SKILL_ROUTER_GEMINI_MODEL", "gemini-decision-1")
    index = js.build_index(library)
    index["groups"] = [["go-tests"], ["commit", "review:pr"]]
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.91}))
    request = "Review PR #482 before I merge it."

    result = js.route(request, index, 2000, selection=js.Selection("vertex"))
    js.log_decision("manual", request, result)

    assert (result["decision"], result["skill"], result["provider"]) == (
        "load",
        "review:pr",
        "vertex",
    )
    assert len(jev["requests"]) == 3
    assert calls.read_text().splitlines() == ["auth print-access-token"], (
        "the parallel ranking requests share one token"
    )
    assert [header(h, "Authorization") for h in jev["headers"]] == [
        "Bearer ya29.fake-vertex-token"
    ] * 3
    assert not any(header(h, "x-goog-api-key") for h in jev["headers"])
    assert {r["model"] for r in jev["requests"]} == {"gemini-decision-2"}, (
        "neither a Jev version nor the Gemini API's model name may reach Vertex"
    )
    assert result["requested_model"] == "gemini-decision-2"
    log = (js.home_dir() / "route.jsonl").read_text()
    assert "ya29" not in log


def test_route_through_vertex_prefers_a_token_in_the_environment(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    gcloud: Callable[[str], Path],
) -> None:
    calls = gcloud("echo from-gcloud")
    monkeypatch.setenv("SKILL_ROUTER_VERTEX_ACCESS_TOKEN", "from-env")
    monkeypatch.setenv("SKILL_ROUTER_VERTEX_MODEL", "gemini-decision-exp")
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.91}))

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        2000,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "load" and not calls.exists()
    assert {header(h, "Authorization") for h in jev["headers"]} == {"Bearer from-env"}
    assert {r["model"] for r in jev["requests"]} == {"gemini-decision-exp"}


@pytest.mark.parametrize(
    ("body", "reason", "detail"),
    [
        (
            (
                "echo 'ERROR: (gcloud.auth.print-access-token) Reauthentication "
                "required.' >&2\necho 'Please run gcloud auth login.' >&2\nexit 1"
            ),
            "gcloud auth print-access-token failed (exit 1)",
            "ERROR: (gcloud.auth.print-access-token) Reauthentication required.",
        ),
        (
            "printf 'part-one\\npart-two\\n'",
            "gcloud auth print-access-token printed no usable token",
            None,
        ),
        ("true", "gcloud auth print-access-token printed no usable token", None),
    ],
)
def test_route_through_vertex_falls_back_when_gcloud_gives_no_token(
    library: Path,
    jev: dict,
    gcloud: Callable[[str], Path],
    body: str,
    reason: str,
    detail: str | None,
) -> None:
    gcloud(body)

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        2000,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "fallback" and jev["requests"] == []
    assert result["reason"] == f"jev unavailable ({reason})"
    assert result.get("detail") == detail


def test_route_through_vertex_falls_back_without_gcloud(
    library: Path, jev: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty-bin"))

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        500,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "fallback" and jev["requests"] == []
    assert result["reason"] == (
        "jev unavailable (SKILL_ROUTER_VERTEX_ACCESS_TOKEN is not set and gcloud "
        "is not on PATH)"
    )


def test_route_through_vertex_stops_a_slow_gcloud_at_the_deadline(
    library: Path, jev: dict, gcloud: Callable[[str], Path]
) -> None:
    gcloud("/bin/sleep 5\necho too-late")
    started = time.monotonic()

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        400,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "fallback" and jev["requests"] == []
    assert result["reason"] == "jev unavailable (timeout)"
    assert time.monotonic() - started < 1.5


def test_route_through_vertex_needs_a_project_before_it_fetches_a_token(
    library: Path, monkeypatch: pytest.MonkeyPatch, gcloud: Callable[[str], Path]
) -> None:
    calls = gcloud("echo token")
    monkeypatch.delenv("SKILL_ROUTER_ENDPOINT", raising=False)

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        500,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "fallback" and not calls.exists()
    assert result["reason"] == (
        "jev unavailable (SKILL_ROUTER_VERTEX_PROJECT or GOOGLE_CLOUD_PROJECT is "
        "not set)"
    )


@pytest.mark.parametrize(
    ("projects", "expected"),
    [
        (
            {"GOOGLE_CLOUD_PROJECT": "shared-project"},
            "/v1beta1/projects/shared-project/locations/global/decisions",
        ),
        (
            {
                "SKILL_ROUTER_VERTEX_PROJECT": "123456789012",
                "GOOGLE_CLOUD_PROJECT": "x",
            },
            "/v1beta1/projects/123456789012/locations/global/decisions",
        ),
        ({"SKILL_ROUTER_VERTEX_PROJECT": "../../v1/evil"}, None),
        ({"SKILL_ROUTER_VERTEX_PROJECT": "My-Project"}, None),
        ({"SKILL_ROUTER_VERTEX_PROJECT": "proj?x=1"}, None),
    ],
)
def test_vertex_endpoint_names_only_a_well_formed_project(
    env: Path,
    monkeypatch: pytest.MonkeyPatch,
    projects: dict[str, str],
    expected: str | None,
) -> None:
    for name, value in projects.items():
        monkeypatch.setenv(name, value)
    vertex = js.PROVIDERS["vertex"]

    if expected is None:
        with pytest.raises(js.JevError, match="not a Google Cloud project"):
            vertex.url()
    else:
        url = vertex.url()
        assert (url.scheme, url.netloc, url.path, url.query) == (
            "https",
            "aiplatform.googleapis.com",
            expected,
            "",
        )


def test_vertex_is_used_only_when_named(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TYPESAFE_API_KEY")
    monkeypatch.setenv("SKILL_ROUTER_VERTEX_ACCESS_TOKEN", "token")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "shared-project")

    assert js.resolve_provider().name == "typesafe"
    assert js.resolve_provider(" Vertex ").name == "vertex"


def test_models_lists_the_vertex_models_without_a_request(
    env: Path,
    jev: dict,
    capsys: pytest.CaptureFixture[str],
    gcloud: Callable[[str], Path],
) -> None:
    calls = gcloud("echo token")

    js.main(["--provider", "vertex", "models"])

    assert capsys.readouterr().out.splitlines() == [
        "provider: vertex; selected model: gemini-decision-2",
        "gemini-decision-2     Gemini Decision 2",
        "gemini-decision-exp   Gemini Decision 1 (preview)",
        "gemini-decision-exp2  Gemini Decision 2 (preview)",
    ]
    assert jev["gets"] == [] and not calls.exists()


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        (
            {},
            (
                "project: MISSING "
                "(SKILL_ROUTER_VERTEX_PROJECT or GOOGLE_CLOUD_PROJECT)\n"
                "api key: from `gcloud auth print-access-token` "
                "(SKILL_ROUTER_VERTEX_ACCESS_TOKEN not set; gcloud found)"
            ),
        ),
        (
            {
                "GOOGLE_CLOUD_PROJECT": "shared-project",
                "SKILL_ROUTER_VERTEX_ACCESS_TOKEN": "token",
            },
            (
                "project: shared-project (GOOGLE_CLOUD_PROJECT)\n"
                "api key: present (SKILL_ROUTER_VERTEX_ACCESS_TOKEN)"
            ),
        ),
    ],
)
def test_auto_status_shows_the_vertex_project_and_token_source(
    library: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    gcloud: Callable[[str], Path],
    settings: dict[str, str],
    expected: str,
) -> None:
    calls = gcloud("echo token")
    for name, value in settings.items():
        monkeypatch.setenv(name, value)

    js.main(["--project", str(library), "--provider", "vertex", "auto", "status"])

    assert (
        capsys.readouterr()
        .out.rstrip()
        .endswith(f"provider: vertex\nmodel: gemini-decision-2\n{expected}")
    )
    assert not calls.exists(), "status must not fetch a token"


def gone(pattern: str) -> bool:
    """Say whether no process whose command line matches `pattern` is left."""
    time.sleep(0.2)
    found = subprocess.run(
        ["/usr/bin/pgrep", "-f", pattern], capture_output=True, check=False
    )
    return found.returncode == 1


def test_route_through_vertex_does_not_wait_for_a_helper_gcloud_leaves_behind(
    library: Path, jev: dict, gcloud: Callable[[str], Path]
) -> None:
    gcloud("( /bin/sleep 7.31 ) &\necho ya29.tok")
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.91}))
    started = time.monotonic()

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        2000,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "load"
    assert time.monotonic() - started < 1.5
    assert {header(h, "Authorization") for h in jev["headers"]} == {"Bearer ya29.tok"}
    assert gone("sleep 7.31"), "the helper must not outlive the route"


def test_route_through_vertex_kills_a_slow_gcloud_with_its_children(
    library: Path, jev: dict, gcloud: Callable[[str], Path]
) -> None:
    gcloud("/bin/sleep 7.32\necho too-late")

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        400,
        selection=js.Selection("vertex"),
    )

    assert result["reason"] == "jev unavailable (timeout)"
    assert gone("sleep 7.32")


def test_route_through_vertex_waits_out_a_cold_start_by_default(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    gcloud: Callable[[str], Path],
) -> None:
    # A first route after an idle spell took 2.7 s; the shared 2 s deadline
    # turned every one of them into a fallback.
    gcloud("/bin/sleep 2.5\necho ya29.cold-token")
    monkeypatch.setenv("SKILL_ROUTER_VERTEX_PROJECT", "my-project-1")
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.91}))

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        None,
        selection=js.Selection("vertex"),
    )

    assert (result["decision"], result["skill"]) == ("load", "review:pr")
    assert result["ms"] >= 2500


def test_route_without_a_deadline_takes_the_providers_own(
    library: Path, monkeypatch: pytest.MonkeyPatch, gcloud: Callable[[str], Path]
) -> None:
    gcloud("/bin/sleep 5\necho too-late")
    monkeypatch.setenv("SKILL_ROUTER_VERTEX_PROJECT", "my-project-1")
    monkeypatch.setitem(
        js.PROVIDERS,
        "vertex",
        dataclasses.replace(js.PROVIDERS["vertex"], timeout_ms=300),
    )

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        None,
        selection=js.Selection("vertex"),
    )

    assert result["reason"] == "jev unavailable (timeout)"
    assert result["ms"] < 1500


@pytest.mark.parametrize("name", list(js.PROVIDERS))
def test_every_provider_deadline_fits_inside_the_hook_timeout(name: str) -> None:
    # Claude Code kills a hook that overruns, and then no decision is logged;
    # the margin covers interpreter start-up and loading the index.
    assert js.PROVIDERS[name].timeout_ms + 500 <= js.HOOK_TIMEOUT_SECONDS * 1000


@pytest.mark.parametrize(
    ("argv", "environ", "expected"),
    [
        ([], None, None),
        ([], "3500", 3500),
        (["--timeout-ms", "900"], "3500", 900),
    ],
)
def test_route_command_passes_the_deadline_it_was_given(
    library: Path,
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
    environ: str | None,
    expected: int | None,
) -> None:
    if environ is not None:
        monkeypatch.setenv("SKILL_ROUTER_TIMEOUT_MS", environ)
    else:
        monkeypatch.delenv("SKILL_ROUTER_TIMEOUT_MS", raising=False)
    seen: list[int | None] = []

    def fake_route(request: str, index: dict, timeout_ms: int | None, **_: object):
        seen.append(timeout_ms)
        return {"decision": "fallback", "skill": None, "reason": "stub", "ms": 0}

    monkeypatch.setattr(js, "route", fake_route)

    js.main(["--project", str(library), *argv, "route", "Review PR #482 please."])

    assert seen == [expected]


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://openrouter.ai/api/v1/systemone",
        "http://aiplatform.googleapis.com/v1beta1/x",
        "https://googleapis.com.example.net/v1beta1/x",
    ],
)
def test_vertex_sends_its_token_to_no_endpoint_but_google_or_loopback(
    library: Path,
    monkeypatch: pytest.MonkeyPatch,
    gcloud: Callable[[str], Path],
    endpoint: str,
) -> None:
    calls = gcloud("echo token")
    monkeypatch.setenv("SKILL_ROUTER_ENDPOINT", endpoint)

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        500,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "fallback" and not calls.exists()
    assert result["reason"] == (
        "jev unavailable (SKILL_ROUTER_ENDPOINT must be a loopback address or an "
        "https googleapis.com host for vertex)"
    )


def test_vertex_accepts_a_googleapis_endpoint_override(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    endpoint = "https://aiplatform.googleapis.com/v1beta1/projects/p/locations/global/decisions"
    monkeypatch.setenv("SKILL_ROUTER_ENDPOINT", endpoint)

    assert js.PROVIDERS["vertex"].url().geturl() == endpoint


@pytest.mark.parametrize(
    ("provider", "env_name"),
    [
        ("vertex", "SKILL_ROUTER_VERTEX_ACCESS_TOKEN"),
        ("typesafe", "TYPESAFE_API_KEY"),
    ],
)
@pytest.mark.parametrize("value", ["tok\n X-Evil: 1", "tok\r\n\tX-Evil: 1", "a\nb"])
def test_route_refuses_a_credential_that_would_break_its_header(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    env_name: str,
    value: str,
) -> None:
    monkeypatch.setenv(env_name, value)

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        500,
        selection=js.Selection(provider),
    )

    assert result["decision"] == "fallback" and jev["requests"] == []
    assert result["reason"] == (
        f"jev unavailable ({env_name} holds whitespace or a control character)"
    )


def test_vertex_ignores_a_gcloud_found_through_a_relative_path_entry(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    gcloud: Callable[[str], Path],
    tmp_path: Path,
) -> None:
    calls = gcloud("echo token")
    monkeypatch.chdir(tmp_path / "fake-bin")
    monkeypatch.setenv("PATH", ".")

    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        500,
        selection=js.Selection("vertex"),
    )

    assert result["decision"] == "fallback" and not calls.exists()
    assert result["reason"].endswith("gcloud is not on PATH)")


def test_auto_status_marks_a_project_that_cannot_be_sent(
    library: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    gcloud: Callable[[str], Path],
) -> None:
    gcloud("echo token")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "My-Project")

    js.main(["--project", str(library), "--provider", "vertex", "auto", "status"])

    assert (
        "project: My-Project (GOOGLE_CLOUD_PROJECT; NOT a project ID or number)"
        in capsys.readouterr().out
    )


def test_hook_names_the_vertex_model_that_decided(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    gcloud: Callable[[str], Path],
) -> None:
    gcloud("echo token")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    jev["responder"] = via_gemini(answers_for("review:pr", {"review:pr": 0.83}))
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    output = json.loads(js.run_hook(json.dumps(event), 2000, js.Selection("vertex")))

    context = output["hookSpecificOutput"]["additionalContext"]
    assert "(gemini-decision-2 confidence 83%)" in context and "Jev" not in context


def test_choice_question_needs_two_options() -> None:
    assert js.choice_question("Which?", {"a": None}) == {}
    assert js.choice_probabilities({}, ["a"]) == {"a": 1.0}
    assert js.choice_probabilities({}, []) == {}
    assert set(js.choice_question("Which?", {"a": None, "b": ""})["which"]) == {
        "type",
        "instructions",
        "criteria",
    }


def test_route_names_the_missing_key_of_the_chosen_provider(
    library: Path, jev: dict
) -> None:
    result = js.route(
        "Review PR #482 before I merge it.",
        js.build_index(library),
        500,
        selection=js.Selection("openrouter"),
    )

    assert result["decision"] == "fallback" and jev["requests"] == []
    assert result["reason"] == "jev unavailable (OPENROUTER_API_KEY is not set)"


def test_route_falls_back_on_an_unknown_provider(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SKILL_ROUTER_PROVIDER", "openruter")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    result = js.route("Review PR #482 before I merge it.", js.build_index(library), 500)
    hook_output = js.run_hook(json.dumps(event), 500)
    pinned_hook_output = js.run_hook(
        json.dumps(event), 500, js.Selection("also-unknown")
    )
    with pytest.raises(SystemExit) as usage_error:
        js.main(["--project", str(library), "--provider", "openruter", "auto", "on"])

    assert usage_error.value.code == 2
    assert result["decision"] == "fallback" and jev["requests"] == []
    assert pinned_hook_output == ""
    logged = [
        json.loads(line)
        for line in (js.home_dir() / "route.jsonl").read_text().splitlines()
    ]
    assert [(entry["mode"], entry["reason"][:35]) for entry in logged] == [
        ("auto", "jev unavailable (unknown provider '"),
        ("auto", "jev unavailable (unknown provider '"),
    ], "both hook calls reached the unknown-provider fallback"
    assert not any(js.auto_enabled(p) for p in js.settings_files(library).values())
    assert result["reason"] == (
        "jev unavailable (unknown provider 'openruter', expected typesafe, "
        "openrouter, gemini or vertex)"
    )
    assert js.judge({"accept": ["review:pr"]}, result) == "fail (error)"
    assert hook_output == ""


@pytest.mark.parametrize(
    ("response", "reason", "detail"),
    [
        (
            (402, {"error": {"code": 402, "message": "Insufficient credits."}}),
            "jev unavailable (http 402)",
            "Insufficient credits.",
        ),
        (
            (400, {"detail": "questions: at most 255 options"}),
            "jev unavailable (http 400)",
            "questions: at most 255 options",
        ),
        (
            (400, {"detail": {"message": "Unknown model.", "code": "model_not_found"}}),
            "jev unavailable (http 400)",
            "Unknown model.",
        ),
        (
            (200, {"error": {"code": 502, "message": "Provider returned error"}}),
            "jev unavailable (response has no answers)",
            "Provider returned error",
        ),
        (
            (
                429,
                {
                    "error": {
                        "message": "Rate limit\nexceeded " + "x" * 300,
                        "metadata": {"raw": "not-for-display"},
                    },
                    "user_id": "not-for-display",
                },
            ),
            "jev unavailable (http 429)",
            "Rate limit exceeded "
            + "x" * (js.ERROR_CHARS - len("Rate limit exceeded …"))
            + "…",
        ),
        (
            (401, {"error": {"message": "No user for key test-key \x1b[31mnow"}}),
            "jev unavailable (http 401)",
            "No user for key [redacted] [31mnow",
        ),
        (
            (401, {"error": {"message": "No user for key test\x01-key"}}),
            "jev unavailable (http 401)",
            "No user for key [redacted]",
        ),
        (
            (422, {"detail": [{"loc": ["body"], "msg": "x"}]}),
            "jev unavailable (http 422)",
            None,
        ),
        ((500, "[" * 200_000), "jev unavailable (http 500)", None),
        ((200, "[" * 200_000), "jev unavailable (response is not JSON)", None),
        (
            (200, "<html>bad gateway</html>"),
            "jev unavailable (response is not JSON)",
            None,
        ),
    ],
)
def test_route_shows_the_message_of_the_provider_and_keeps_it_out_of_the_log(
    library: Path,
    jev: dict,
    response: tuple[int, object],
    reason: str,
    detail: str | None,
) -> None:
    jev["responder"] = lambda payload: response
    request = "Review PR #482 before I merge it."

    result = js.route(request, js.build_index(library), 2000)
    js.log_decision("manual", request, result)

    assert result["decision"] == "fallback" and result["reason"] == reason
    assert result.get("detail") == detail
    shown = f"{reason}: {detail}" if detail else reason
    assert f"decision: fallback ({shown}; " in js.format_result(result)
    logged = json.loads((js.home_dir() / "route.jsonl").read_text().splitlines()[-1])
    assert logged["reason"] == reason and "detail" not in logged


@pytest.mark.parametrize(
    "usage",
    [
        {"input_tokens": None, "cost": float("nan")},
        {"input_tokens": "many", "cost": True},
        {"input_tokens": 10**400, "cost": 1e308},
        "not an object",
        None,
    ],
)
def test_route_decides_even_when_the_usage_figures_are_not_numbers(
    library: Path, jev: dict, usage: object
) -> None:
    answers = answers_for("review:pr", {"review:pr": 0.91})
    jev["responder"] = lambda payload: (
        200,
        {"model": "jev-test", "answers": answers(payload), "usage": usage},
    )

    result = js.route(
        "Review PR #482 before I merge it.", js.build_index(library), 2000
    )

    assert (result["decision"], result["skill"]) == ("load", "review:pr")
    assert result["tokens"] == 0 and "cost" not in result


def test_hook_emits_context_only_for_a_match(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    jev["responder"] = answers_for("review:pr", {"review:pr": 0.83})
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    matched = json.loads(js.run_hook(json.dumps(event), 2000))
    jev["responder"] = answers_for("review:pr", {"review:pr": 0.3})
    unmatched = js.run_hook(json.dumps(event), 2000)

    context = matched["hookSpecificOutput"]["additionalContext"]
    assert matched["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "`review:pr`" in context and "83%" in context
    assert unmatched == ""
    log = (js.home_dir() / "route.jsonl").read_text().splitlines()
    assert len(log) == 2 and "Review PR" not in log[0]


def test_hook_routes_through_the_provider_it_is_given(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    jev["responder"] = via_openrouter(answers_for("review:pr", {"review:pr": 0.83}))
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    pinned = js.Selection("openrouter", "typesafe/jev-1.13")

    matched = json.loads(js.run_hook(json.dumps(event), 2000, pinned))

    assert "`review:pr`" in matched["hookSpecificOutput"]["additionalContext"]
    assert jev["headers"][0]["Authorization"] == "Bearer openrouter-test-key"
    assert [r["model"] for r in jev["requests"]] == ["typesafe/jev-1.13"] * 2


@pytest.mark.parametrize(
    "event",
    [
        {"prompt": "/commit everything"},
        {"prompt": "ok thanks"},
        {"prompt": "Review PR #482 before merging.", "source": "loop_wakeup"},
        "not json",
    ],
)
def test_hook_skips_turns_it_should_not_route(
    library: Path, jev: dict, event: object
) -> None:
    text = event if isinstance(event, str) else json.dumps(event)

    assert js.run_hook(text, 500) == "" and jev["requests"] == []


def test_set_auto_adds_and_removes_only_its_own_hook(env: Path) -> None:
    settings = env / "project" / ".claude" / "settings.local.json"
    settings.parent.mkdir()
    other = {"hooks": [{"type": "command", "command": "echo other"}]}
    settings.write_text(
        json.dumps(
            {
                "permissions": {"allow": ["Bash(ls)"]},
                "hooks": {"UserPromptSubmit": [other]},
            },
            indent=4,
        )
        + "\n"
    )
    settings.chmod(0o600)
    before = settings.read_text()

    assert js.set_auto(settings, True) is True
    assert js.set_auto(settings, True) is False
    enabled = json.loads(settings.read_text())
    assert js.auto_enabled(settings) is True
    assert js.set_auto(settings, False) is True

    entries = enabled["hooks"]["UserPromptSubmit"]
    assert entries[0] == other and len(entries) == 2
    assert entries[1]["hooks"][0]["command"].endswith("skill_router.py hook")
    assert settings.read_text() == before
    assert stat.S_IMODE(settings.stat().st_mode) == 0o600
    assert js.auto_enabled(settings) is False


def test_auto_on_pins_the_provider_named_on_the_command_line(
    library: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    local = js.settings_files(library)["local"]

    js.main(["--project", str(library), "--provider", "openrouter", "auto", "on"])
    pinned = json.loads(local.read_text())["hooks"]["UserPromptSubmit"]
    out = capsys.readouterr().out
    js.main(["--project", str(library), "auto", "on"])
    unpinned = json.loads(local.read_text())["hooks"]["UserPromptSubmit"]
    js.main(["--project", str(library), "auto", "off"])

    assert len(pinned) == 1 and pinned[0]["hooks"][0]["command"].endswith(
        "skill_router.py --provider=openrouter hook"
    )
    assert "provider pinned to openrouter" in out
    assert out.rstrip().endswith(
        "automatic routing: ON: local\nprovider: openrouter\nmodel: jev-latest\n"
        "api key: MISSING (OPENROUTER_API_KEY)"
    )
    assert len(unpinned) == 1 and unpinned[0]["hooks"][0]["command"].endswith(
        "skill_router.py hook"
    )
    assert not local.exists() or not js.auto_enabled(local)


def test_auto_status_reports_an_unknown_provider(
    library: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SKILL_ROUTER_PROVIDER", "openruter")

    js.main(["--project", str(library), "auto", "status"])

    assert (
        capsys.readouterr()
        .out.rstrip()
        .endswith(
            "automatic routing: OFF\n"
            "provider: unknown provider 'openruter', expected typesafe, openrouter, "
            "gemini or vertex"
        )
    )


def test_auto_off_without_a_scope_clears_every_scope(
    library: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    js.main(["--project", str(library), "auto", "on"])
    js.main(["--project", str(library), "auto", "on", "--scope", "user"])
    files = js.settings_files(library)
    enabled = [scope for scope, path in files.items() if js.auto_enabled(path)]

    js.main(["--project", str(library), "auto", "off"])

    assert enabled == ["user", "local"]
    assert not any(js.auto_enabled(path) for path in files.values())
    assert "enabledPlugins" in files["user"].read_text()
    assert not files["project"].exists()
    assert (
        capsys.readouterr()
        .out.rstrip()
        .endswith(
            "automatic routing: OFF\nprovider: typesafe\nmodel: jev-latest\n"
            "api key: present (TYPESAFE_API_KEY)"
        )
    )


def test_set_auto_off_does_not_create_a_settings_file(env: Path) -> None:
    settings = env / "project" / ".claude" / "settings.local.json"

    assert js.set_auto(settings, False) is False and not settings.exists()


def test_set_auto_refuses_a_file_that_is_not_json(env: Path) -> None:
    settings = env / "settings.json"
    settings.write_text("{ // comment\n}\n")

    with pytest.raises(SystemExit):
        js.set_auto(settings, True)

    assert settings.read_text() == "{ // comment\n}\n"


@pytest.mark.parametrize(
    ("accept", "result", "verdict"),
    [
        (["a"], {"decision": "load", "skill": "a", "reason": "match"}, "pass"),
        (["a"], {"decision": "load", "skill": "b", "reason": "match"}, "fail (wrong)"),
        (
            ["a"],
            {"decision": "fallback", "skill": None, "reason": "below"},
            "fail (miss)",
        ),
        (
            ["a"],
            {
                "decision": "fallback",
                "skill": None,
                "reason": "jev unavailable (timeout)",
            },
            "fail (error)",
        ),
        ([], {"decision": "fallback", "skill": None, "reason": "below"}, "pass"),
        (
            ["a", "None"],
            {"decision": "fallback", "skill": None, "reason": "below"},
            "pass",
        ),
        ([], {"decision": "load", "skill": "a", "reason": "match"}, "fail (wrong)"),
        (None, {"decision": "load", "skill": "a", "reason": "match"}, "unjudged"),
    ],
)
def test_judge(accept: object, result: dict, verdict: str) -> None:
    assert js.judge({"accept": accept}, result) == verdict


def test_validate_prints_the_report_table(
    library: Path, jev: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    jev["responder"] = answers_for("review:pr", {"review:pr": 0.9})

    js.main(["--project", str(library), "validate"])

    out = capsys.readouterr().out
    assert "| Engineering request | Selected skill | Confidence | Correctness |" in out
    assert out.count("| review:pr | 90% |") == 10
    assert "fail (wrong)" in out and "unjudged 9" in out
    assert "Expected answers, fixed before routing:" in out
    assert "  10: ['None']" in out and "  1: not set" in out


def test_route_explain_and_validate_show_what_openrouter_charged(
    library: Path,
    jev: dict,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    jev["responder"] = via_openrouter(answers_for("review:pr", {"review:pr": 0.9}))
    common = ["--project", str(library), "--provider", "openrouter"]

    js.main([*common, "route", "Review PR #482 before I merge it.", "--explain"])
    explained = capsys.readouterr().out
    js.main([*common, "validate"])
    validated = capsys.readouterr().out

    assert explained.startswith("skill: review:pr\nconfidence: 90%\ndecision: load")
    assert (
        "provider: openrouter; model: typesafe/jev-test; requested: jev-latest; "
        "cost: $0.000008\n" in explained
    )
    assert "tokens 2000; cost $0.000084" in validated


@pytest.mark.parametrize(
    ("variables", "provider", "named", "expected"),
    [
        ({}, "typesafe", None, "jev-latest"),
        ({}, "openrouter", None, "jev-latest"),
        ({"SKILL_ROUTER_MODEL": "jev-1.14.0"}, "typesafe", None, "jev-1.14.0"),
        ({"SKILL_ROUTER_MODEL": "jev-1.14.0"}, "openrouter", None, "jev-1.14.0"),
        (
            {
                "SKILL_ROUTER_MODEL": "jev-1.14.0",
                "SKILL_ROUTER_OPENROUTER_MODEL": "jev-1.14",
            },
            "openrouter",
            None,
            "jev-1.14",
        ),
        (
            {
                "SKILL_ROUTER_MODEL": "jev-1.14.0",
                "SKILL_ROUTER_OPENROUTER_MODEL": "jev-1.14",
            },
            "typesafe",
            None,
            "jev-1.14.0",
        ),
        (
            {
                "SKILL_ROUTER_TYPESAFE_MODEL": "jev-1.13.0",
                "SKILL_ROUTER_OPENROUTER_MODEL": "liquid/d1.2",
            },
            "typesafe",
            None,
            "jev-1.13.0",
        ),
        (
            {"SKILL_ROUTER_TYPESAFE_MODEL": "jev-1.13.0"},
            "typesafe",
            " jev-preview ",
            "jev-preview",
        ),
        ({}, "openrouter", "~typesafe/jev-latest", "~typesafe/jev-latest"),
        ({}, "gemini", None, "gemini-decision-2"),
        ({"SKILL_ROUTER_MODEL": "jev-1.14.0"}, "gemini", None, "gemini-decision-2"),
        (
            {"SKILL_ROUTER_MODEL": "jev-1.14.0", "SKILL_ROUTER_GEMINI_MODEL": "g-2"},
            "gemini",
            None,
            "g-2",
        ),
        ({"SKILL_ROUTER_GEMINI_MODEL": "g-2"}, "gemini", "g-3", "g-3"),
        (
            {},
            "openrouter",
            "perplexity/pplx-decider-flash-v1.3:free",
            "perplexity/pplx-decider-flash-v1.3:free",
        ),
    ],
)
def test_resolve_model(
    env: Path,
    monkeypatch: pytest.MonkeyPatch,
    variables: dict[str, str],
    provider: str,
    named: str | None,
    expected: str,
) -> None:
    for name, value in variables.items():
        monkeypatch.setenv(name, value)

    assert js.resolve_model(js.PROVIDERS[provider], named) == expected


@pytest.mark.parametrize(
    "name", ["-rf", "two words", "   ", "tab\tbed", "esc\x1b[0m", "x" * 201]
)
def test_an_unusable_model_name_is_a_fallback_or_a_usage_error(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv("SKILL_ROUTER_MODEL", name)
    index = js.build_index(library)

    from_environment = js.route("Review PR #482 before I merge it.", index, 500)
    from_hook_pin = js.route(
        "Review PR #482 before I merge it.",
        index,
        500,
        selection=js.Selection(model=name),
    )
    with pytest.raises(SystemExit) as usage_error:
        js.main(["--project", str(library), f"--model={name}", "auto", "on"])

    assert usage_error.value.code == 2
    for result in (from_environment, from_hook_pin):
        assert result["decision"] == "fallback" and result["provider"] == "typesafe"
        assert result["reason"].startswith("jev unavailable (invalid model name ")
        assert "\x1b" not in result["reason"] and "\t" not in result["reason"]
    assert jev["requests"] == []
    assert not any(js.auto_enabled(p) for p in js.settings_files(library).values())


def test_route_asks_the_selected_model_and_reports_it(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SKILL_ROUTER_MODEL", "jev-latest")
    monkeypatch.setenv("SKILL_ROUTER_TYPESAFE_MODEL", "jev-1.13.0")
    jev["responder"] = answers_for("review:pr", {"review:pr": 0.91})
    request = "Review PR #482 before I merge it."
    index = js.build_index(library)

    from_variable = js.route(request, index, 2000)
    from_argument = js.route(
        request, index, 2000, selection=js.Selection(model="jev-preview")
    )
    js.log_decision("manual", request, from_argument)

    assert [r["model"] for r in jev["requests"]] == ["jev-1.13.0"] * 2 + [
        "jev-preview"
    ] * 2
    assert (from_variable["requested_model"], from_variable["model"]) == (
        "jev-1.13.0",
        "jev-test",
    )
    assert from_argument["decision"] == "load"
    logged = json.loads((js.home_dir() / "route.jsonl").read_text().splitlines()[-1])
    assert (logged["requested_model"], logged["model"]) == ("jev-preview", "jev-test")


def test_route_falls_back_when_a_model_refuses_to_answer(
    library: Path, jev: dict
) -> None:
    answers = answers_for("review:pr", {"review:pr": 0.91})

    def refuse(payload: dict) -> dict:
        out = answers(payload)
        for key in out:
            if key.startswith("fits::"):
                out[key] = {"type": "refusal", "refusal": "I cannot judge this."}
        return out

    jev["responder"] = refuse

    result = js.route(
        "Review PR #482 before I merge it.", js.build_index(library), 2000
    )

    assert result["decision"] == "fallback"
    assert result["reason"] == "jev unavailable (unexpected answer shape: KeyError)"


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        (
            ["--provider", "openrouter", "--model", "jev-1.14"],
            ["--provider=openrouter", "--model=jev-1.14", "hook"],
        ),
        (
            ["--model", "jev-1.13.0"],
            ["--provider=typesafe", "--model=jev-1.13.0", "hook"],
        ),
        (
            ["--provider=openrouter", "--model=~typesafe/jev-latest"],
            ["--provider=openrouter", "--model=~typesafe/jev-latest", "hook"],
        ),
        (
            ["--provider", " ", "--model", " jev-1.13.0 "],
            ["--provider=typesafe", "--model=jev-1.13.0", "hook"],
        ),
        (
            ["--provider=OpenRouter", "--model=vendor/a$HOME;b`id`'c\"d*"],
            ["--provider=openrouter", "--model=vendor/a$HOME;b`id`'c\"d*", "hook"],
        ),
    ],
)
def test_auto_on_pins_the_model_together_with_its_provider(
    library: Path,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    words: list[str],
) -> None:
    local = js.settings_files(library)["local"]

    js.main(["--project", str(library), *arguments, "auto", "on"])
    entries = json.loads(local.read_text())["hooks"]["UserPromptSubmit"]
    out = capsys.readouterr().out
    command = entries[0]["hooks"][0]["command"]
    # A shell reads the command, so a shell says which words it holds.
    parsed = subprocess.run(
        ["sh", "-c", f"printf '%s\\n' {command}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    js.main(["--project", str(library), "auto", "off"])

    assert len(entries) == 1 and parsed[-3:] == words
    assert parsed[-4].endswith("skill_router.py")
    provider, model = (word.split("=", 1)[1] for word in words[:2])
    assert f"provider pinned to {provider}, model pinned to {model}" in out
    assert not js.auto_enabled(local)


@pytest.mark.parametrize(
    ("provider", "listing", "path", "lines"),
    [
        (
            "typesafe",
            {
                "models": [
                    {
                        "name": "jev-latest",
                        "description": "General-purpose\nsystem one model.",
                        "release_date": "2026-10-14",
                    },
                    {"name": "jev-1.13.0", "description": "", "release_date": ""},
                    {"description": "an entry without a name"},
                    "not an object",
                ]
            },
            "/v1/models",
            [
                "provider: typesafe; selected model: jev-1.13.0",
                "jev-1.13.0",
                "jev-latest  2026-10-14; General-purpose system one model.",
            ],
        ),
        (
            "openrouter",
            {
                "data": [
                    {
                        "id": "typesafe/jev-1.14",
                        "name": "TypeSafe: Jev 1.14",
                        "pricing": {"prompt": "0.000000042", "completion": "0"},
                        "endpoints": ["/api/alpha/decisions"],
                    },
                    {
                        "id": "perplexity/pplx-decider-flash-v1.3:free",
                        "name": "Perplexity: Decider Flash V1.3 (free)",
                        "pricing": {"prompt": "0"},
                        "endpoints": ["/api/alpha/decisions", "/api/alpha/extractions"],
                    },
                    {
                        "id": "cloudflare/clairic",
                        "name": "Cloudflare: Clairic",
                        "pricing": {"prompt": "0.0000001"},
                        "endpoints": ["/api/alpha/extractions"],
                    },
                    {"id": "vendor/priced-oddly\x1b[2J", "pricing": {"prompt": "-1"}},
                ]
            },
            "/v1/models?output_modalities=decisions",
            [
                "provider: openrouter; selected model: jev-1.13.0",
                "perplexity/pplx-decider-flash-v1.3:free  "
                "Perplexity: Decider Flash V1.3 (free); free",
                "typesafe/jev-1.14                        "
                "TypeSafe: Jev 1.14; $0.042 per Mtok",
                "vendor/priced-oddly[2J",
            ],
        ),
    ],
)
def test_models_lists_what_the_selected_provider_offers(
    library: Path,
    jev: dict,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    listing: dict,
    path: str,
    lines: list[str],
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    jev["models"] = (200, listing)
    key = {"typesafe": "test-key", "openrouter": "openrouter-test-key"}[provider]

    js.main(["--provider", provider, "--model", "jev-1.13.0", "models"])

    assert capsys.readouterr().out.splitlines() == lines
    assert jev["gets"] == [(path, f"Bearer {key}")] and jev["requests"] == []


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (
            (401, {"error": {"message": "No cookie auth credentials found"}}),
            "cannot list models (http 401): No cookie auth credentials found",
        ),
        ((302, {}), "cannot list models (http 302)"),
        ((200, {"answers": {}}), "cannot list models (response has no models)"),
        ((200, ["jev-latest"]), "cannot list models (response has no models)"),
    ],
)
def test_models_reports_a_failure_in_one_line(
    library: Path, jev: dict, response: tuple[int, object], message: str
) -> None:
    jev["models"] = response

    with pytest.raises(SystemExit) as failure:
        js.main(["models"])

    assert str(failure.value) == message


def test_models_needs_the_key_of_the_selected_provider(
    library: Path, jev: dict
) -> None:
    with pytest.raises(SystemExit) as failure:
        js.main(["--provider", "openrouter", "models"])

    assert str(failure.value) == "cannot list models (OPENROUTER_API_KEY is not set)"
    assert jev["gets"] == []


def test_auto_status_shows_the_model_each_provider_would_ask(
    library: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SKILL_ROUTER_TYPESAFE_MODEL", "jev-1.13.0")
    monkeypatch.setenv("SKILL_ROUTER_OPENROUTER_MODEL", "liquid/d1.2")
    common = ["--project", str(library)]

    js.main([*common, "auto", "status"])
    js.main([*common, "--provider", "openrouter", "auto", "status"])
    js.main([*common, "--model", "jev-preview", "auto", "status"])

    assert [
        line for line in capsys.readouterr().out.splitlines() if "model" in line
    ] == ["model: jev-1.13.0", "model: liquid/d1.2", "model: jev-preview"]


@pytest.mark.parametrize(
    ("arguments", "variables", "sent"),
    [
        (["--model=-x"], {}, 0),
        (["--provider=bogus"], {}, 0),
        (["--provider=-x", "--model=two words"], {}, 0),
        ([], {"SKILL_ROUTER_PROVIDER": "bogus", "SKILL_ROUTER_MODEL": "-x"}, 0),
        (["--model=--"], {}, None),
        (["--model="], {}, 1),
        ([], {}, 1),
    ],
)
def test_the_hook_process_never_fails_on_the_names_it_is_given(
    library: Path,
    jev: dict,
    monkeypatch: pytest.MonkeyPatch,
    arguments: list[str],
    variables: dict[str, str],
    sent: int | None,
) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    done = subprocess.run(
        [sys.executable, js.__file__, *arguments, "hook"],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=os.environ.copy(),
        timeout=30,
    )

    assert (done.returncode, done.stdout) == (0, "")
    assert "Traceback" not in done.stderr and "usage:" not in done.stderr
    assert sent is None or len(jev["requests"]) == sent


def test_the_hook_process_routes_with_the_names_pinned_in_its_command(
    library: Path, jev: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(library))
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    monkeypatch.setenv("SKILL_ROUTER_MODEL", "jev-1.14.0")
    jev["responder"] = via_openrouter(answers_for("review:pr", {"review:pr": 0.83}))
    command = js.hook_command(js.Selection("openrouter", "~typesafe/jev-latest"))
    command = command.replace(
        js.shlex.quote(str(js.installed_script())), js.shlex.quote(js.__file__)
    )
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "Review PR #482 please."}

    done = subprocess.run(
        command,
        shell=True,
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=os.environ.copy(),
        timeout=30,
    )

    context = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
    assert done.returncode == 0 and "`review:pr`" in context and "83%" in context
    assert [r["model"] for r in jev["requests"]] == ["~typesafe/jev-latest"] * 2
    assert jev["headers"][0]["Authorization"] == "Bearer openrouter-test-key"


def test_route_explain_cleans_the_model_name_a_provider_returns(
    library: Path, jev: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_for("review:pr", {"review:pr": 0.9})
    jev["responder"] = lambda payload: (
        200,
        {"model": "evil\x1b]0;x\x07\nfake: line", "answers": answers(payload)},
    )

    js.main(
        [
            "--project",
            str(library),
            "route",
            "Review PR #482 before I merge it.",
            "--explain",
        ]
    )

    out = capsys.readouterr().out
    assert "\x1b" not in out and "\x07" not in out
    assert (
        "provider: typesafe; model: evil]0;x fake: line; requested: jev-latest\n" in out
    )


@pytest.mark.parametrize(
    ("provider", "suffix", "path"),
    [
        ("typesafe", "/", "/v1/models"),
        ("typesafe", "?api-version=2", "/v1/models?api-version=2"),
        (
            "openrouter",
            "/?api-version=2",
            "/v1/models?api-version=2&output_modalities=decisions",
        ),
    ],
)
def test_models_is_fetched_next_to_the_endpoint(
    library: Path,
    jev: dict,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    suffix: str,
    path: str,
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    monkeypatch.setenv(
        "SKILL_ROUTER_ENDPOINT", os.environ["SKILL_ROUTER_ENDPOINT"] + suffix
    )
    jev["models"] = (
        200,
        {
            "models": None,
            "data": [{"id": "vendor/model", "pricing": {"prompt": 10**400}}],
        },
    )

    js.main(["--provider", provider, "models"])

    assert [got[0] for got in jev["gets"]] == [path]
    assert capsys.readouterr().out.splitlines()[1:] == ["vendor/model"]


def test_models_lists_even_when_the_configured_model_is_unusable(
    library: Path,
    jev: dict,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SKILL_ROUTER_MODEL", "two words")
    jev["models"] = (200, {"models": [{"name": "jev-latest"}]})

    js.main(["models"])

    assert capsys.readouterr().out.splitlines() == [
        "provider: typesafe; selected model: invalid model name 'two words'",
        "jev-latest",
    ]


def test_a_bare_double_dash_value_is_not_a_traceback(
    library: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # argparse rejects the value from Python 3.12 on and stores a list before it.
    try:
        js.main(["--project", str(library), "--model=--", "auto", "status"])
    except SystemExit as stop:
        assert stop.code == 2
    else:
        assert "model: jev-latest" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("explicit", "env_vars", "script", "expected"),
    [
        ("agy", {}, None, "agy"),
        ("antigravity", {}, None, "agy"),
        ("CLAUDE", {}, None, "claude"),
        (None, {"SKILL_ROUTER_HOST": " Antigravity "}, None, "agy"),
        (
            None,
            {"SKILL_ROUTER_HOST": "claude", "ANTIGRAVITY_AGENT": "1"},
            None,
            "claude",
        ),
        (None, {}, "/tmp/x/.agents/plugins/skill-router/skill_router.py", "agy"),
        (None, {}, "/tmp/x/.claude/skill-router/skill_router.py", "claude"),
        (
            None,
            {},
            "/tmp/x/claude-agent-plugins/cache/zchee-agent/skill-router/0.1.0/s.py",
            "claude",
        ),
        (None, {"ANTIGRAVITY_AGENT": "1"}, "/tmp/neutral/skill_router.py", "agy"),
        (
            None,
            {"CLAUDECODE": "1", "ANTIGRAVITY_AGENT": "1"},
            "/tmp/neutral/skill_router.py",
            "claude",
        ),
        (None, {}, "/tmp/neutral/skill_router.py", "claude"),
    ],
)
def test_resolve_host(
    env: Path,
    monkeypatch: pytest.MonkeyPatch,
    explicit: str | None,
    env_vars: dict[str, str],
    script: str | None,
    expected: str,
) -> None:
    for name, value in env_vars.items():
        monkeypatch.setenv(name, value)
    path = Path(script) if script else None
    assert js.resolve_host(explicit, script_path=path) == expected


def test_resolve_host_detects_installed_script_under_gemini_or_claude_home(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gemini = env / "gemini"
    claude = env / "claude"
    monkeypatch.setenv("GEMINI_HOME", str(gemini))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude))
    assert (
        js.resolve_host(script_path=gemini / "skill-router" / "skill_router.py")
        == "agy"
    )
    assert (
        js.resolve_host(script_path=claude / "skill-router" / "skill_router.py")
        == "claude"
    )


def test_unknown_host_exits_2_on_cli_and_fails_open_in_hook(
    library: Path, jev: dict
) -> None:
    with pytest.raises(SystemExit) as usage_error:
        js.main(["--project", str(library), "--host", "bogus", "auto", "status"])
    assert usage_error.value.code == 2

    event = {"hookEventName": "PreInvocation", "lastUserInput": "Review PR #482."}
    done = subprocess.run(
        [sys.executable, js.__file__, "--host=bogus", "hook"],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=os.environ.copy(),
        timeout=30,
    )
    assert done.returncode == 0
    assert done.stdout.strip() == "{}"
    assert jev["requests"] == []


def test_home_dir_isolates_claude_and_agy_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SKILL_ROUTER_HOME", raising=False)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("GEMINI_HOME", str(tmp_path / "gemini"))

    assert js.home_dir("claude") == tmp_path / "claude" / "skill-router"
    assert js.home_dir("agy") == tmp_path / "gemini" / "skill-router"

    monkeypatch.setenv("SKILL_ROUTER_HOME", str(tmp_path / "custom"))
    assert js.home_dir("claude") == tmp_path / "custom"
    assert js.home_dir("agy") == tmp_path / "custom"


@pytest.fixture
def agy_library(env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Create an Antigravity workspace and global skill/plugin layout."""
    gemini = env / "gemini"
    gcfg = gemini / "config"
    project = env / "project"
    (project / ".git").mkdir()
    monkeypatch.setenv("GEMINI_HOME", str(gemini))

    write_skill(project / ".agents" / "skills", "shared", "Workspace wins.")
    write_skill(gcfg / "skills", "shared", "Global loses.")
    write_skill(gcfg / "skills", "global-only", "Global personal skill.")
    write_skill(
        gcfg / "skills",
        "hidden-agy",
        "Hidden skill.",
        "disable-model-invocation: true\n",
    )
    write_skill(gemini / "antigravity-cli" / "skills", "cli-tool", "CLI local skill.")

    # Native .antigravity-plugin manifest with custom skills path
    p_native = gcfg / "plugins" / "native-kit"
    (p_native / ".antigravity-plugin").mkdir(parents=True)
    (p_native / ".antigravity-plugin" / "plugin.json").write_text(
        json.dumps({"name": "native-kit", "skills": ["./extra-skills/nested"]}),
        encoding="utf-8",
    )
    write_skill(p_native / "skills", "native-one", "Default plugin skill.")
    write_skill(p_native / "extra-skills", "nested", "Custom path skill.")

    # .gemini-plugin manifest with frontmatter name differing from folder
    p_gem = gcfg / "plugins" / "gem-kit"
    (p_gem / ".gemini-plugin").mkdir(parents=True)
    (p_gem / ".gemini-plugin" / "plugin.json").write_text(
        json.dumps({"name": "gem-kit"}), encoding="utf-8"
    )
    custom_dir = p_gem / "skills" / "folder-alias"
    custom_dir.mkdir(parents=True)
    (custom_dir / "SKILL.md").write_text(
        "---\nname: fm-name\ndescription: Frontmatter name wins.\n---\nBody.\n",
        encoding="utf-8",
    )

    # Disabled plugin via manifest flag
    p_off = gcfg / "plugins" / "off-kit"
    p_off.mkdir(parents=True)
    (p_off / "plugin.json").write_text(
        json.dumps({"name": "off-kit", "disabled": True}), encoding="utf-8"
    )
    write_skill(p_off / "skills", "disabled-skill", "Must be skipped.")

    # Agent Plugins schema ignores native `skills` list
    p_spec = gcfg / "plugins" / "spec-kit"
    p_spec.mkdir(parents=True)
    (p_spec / "plugin.json").write_text(
        json.dumps(
            {
                "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
                "name": "spec-kit",
                "skills": ["./extra"],
            }
        ),
        encoding="utf-8",
    )
    write_skill(p_spec / "skills", "spec-default", "Loaded from skills/.")
    write_skill(p_spec / "extra", "spec-extra", "Ignored under agent-plugins schema.")

    # Shared external plugins referenced through .agents/plugins.json include_only
    shared_plugins = project / "repo-plugins"
    p_sr = shared_plugins / "skill-router"
    (p_sr / ".antigravity-plugin").mkdir(parents=True)
    (p_sr / ".antigravity-plugin" / "plugin.json").write_text(
        json.dumps({"name": "skill-router"}), encoding="utf-8"
    )
    write_skill(p_sr / "skills", "skill-router", "Routes requests.")
    p_other = shared_plugins / "other-plugin"
    p_other.mkdir(parents=True)
    (p_other / "plugin.json").write_text(
        json.dumps({"name": "other-plugin"}), encoding="utf-8"
    )
    write_skill(p_other / "skills", "other-skill", "Excluded by include_only.")
    (project / ".agents" / "plugins.json").write_text(
        json.dumps(
            {"entries": [{"path": "repo-plugins", "include_only": ["skill-router"]}]}
        ),
        encoding="utf-8",
    )

    # skills.json with inherits and exclude
    ext_skills = env / "ext-skills"
    write_skill(ext_skills, "kept-ext", "Inherited skill.")
    write_skill(ext_skills, "drop-ext", "Excluded skill.")
    base_manifest = env / "base-skills.json"
    base_manifest.write_text(
        json.dumps({"entries": [{"path": str(ext_skills)}]}), encoding="utf-8"
    )
    (project / ".agents" / "skills.json").write_text(
        json.dumps(
            {
                "inherits": [
                    {"path": str(base_manifest), "exclude": ["drop-ext"]}
                ]
            }
        ),
        encoding="utf-8",
    )
    return project


def test_agy_build_index_precedence_and_json_configs(agy_library: Path) -> None:
    index = js.build_index(agy_library, host="agy")
    by_name = {s["name"]: s for s in index["skills"]}

    assert index["host"] == "agy"
    assert sorted(by_name) == [
        "cli-tool",
        "fm-name",
        "global-only",
        "kept-ext",
        "native-one",
        "nested",
        "shared",
        "skill-router",
        "spec-default",
    ]
    assert by_name["shared"]["desc"] == "Workspace wins."
    assert by_name["shared"]["source"] == "project"
    assert by_name["skill-router"]["source"] == "plugin:skill-router"
    assert by_name["native-one"]["source"] == "plugin:native-kit"
    assert by_name["nested"]["source"] == "plugin:native-kit"
    assert by_name["fm-name"]["source"] == "plugin:gem-kit"
    assert by_name["kept-ext"]["source"] == "project"


def test_agy_cli_enabled_plugins_overrides_manifest_disabled(
    agy_library: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gcfg = Path(os.environ["GEMINI_HOME"]) / "config"
    native_path = (gcfg / "plugins" / "native-kit").resolve()
    off_path = (gcfg / "plugins" / "off-kit").resolve()
    fake_bin = tmp_path / "agy-bin"
    fake_bin.mkdir()
    fake_agy = fake_bin / "agy"
    payload = json.dumps(
        [
            {"name": "native-kit", "path": str(native_path), "enabled": False},
            {"name": "off-kit", "path": str(off_path), "enabled": True},
        ]
    )
    fake_agy.write_text(f"#!/bin/sh\nprintf '%s\\n' '{payload}'\n")
    fake_agy.chmod(0o755)
    monkeypatch.setenv("PATH", str(fake_bin))

    enabled_map = js._agy_cli_enabled_plugins(run=True)
    assert enabled_map == {native_path: False, off_path: True}

    monkeypatch.setattr(js, "_agy_cli_enabled_plugins", lambda run=None: enabled_map)
    by_name = {s["name"]: s for s in js.build_index(agy_library, host="agy")["skills"]}
    assert "native-one" not in by_name
    assert "disabled-skill" in by_name


def test_agy_index_rebuilds_when_skill_changes(agy_library: Path) -> None:
    first = js.load_index(agy_library, host="agy")
    time.sleep(0.01)
    write_skill(agy_library / ".agents" / "skills", "brand-new", "Added later.")
    second = js.load_index(agy_library, host="agy")
    assert len(second["skills"]) == len(first["skills"]) + 1


def test_agy_pre_invocation_hook_routes_only_on_turn_start(
    agy_library: Path, jev: dict, tmp_path: Path
) -> None:
    jev["responder"] = answers_for("skill-router", {"skill-router": 0.92})
    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text(
        json.dumps({"source": "USER_EXPLICIT", "type": "USER_INPUT"})
        + "\n"
        + json.dumps({"source": "SYSTEM_SDK", "type": "SYSTEM_MESSAGE"})
        + "\n",
        encoding="utf-8",
    )
    event = {
        "hookEventName": "PreInvocation",
        "invocationNum": 0,
        "lastUserInput": "Route this request to the right skill please.",
        "cwd": str(agy_library),
        "transcriptPath": str(transcript),
    }

    matched = json.loads(js.run_hook(json.dumps(event), 2000, host="agy"))
    msg = matched["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "`skill-router`" in msg
    assert "read_file" in msg
    assert "SKILL.md" in msg
    assert len(jev["requests"]) == 2

    # Subsequent invocation in the same turn is a no-op
    followup = {**event, "invocationNum": 1}
    assert js.run_hook(json.dumps(followup), 2000, host="agy") == "{}"
    assert len(jev["requests"]) == 2

    # Non-human wakeup transcript is skipped
    wakeup_tx = tmp_path / "wakeup.jsonl"
    wakeup_tx.write_text(
        json.dumps({"source": "SYSTEM", "type": "SYSTEM_MESSAGE"}) + "\n",
        encoding="utf-8",
    )
    assert (
        js.run_hook(
            json.dumps({**event, "transcriptPath": str(wakeup_tx)}), 2000, host="agy"
        )
        == "{}"
    )
    assert len(jev["requests"]) == 2

    # Short prompt, slash command, invalid JSON, and fallback all return "{}"
    for bad in (
        json.dumps({**event, "lastUserInput": "hi"}),
        json.dumps({**event, "lastUserInput": "/help me please"}),
        "not json",
    ):
        assert js.run_hook(bad, 2000, host="agy") == "{}"

    jev["responder"] = answers_for("skill-router", {"skill-router": 0.2})
    assert js.run_hook(json.dumps(event), 2000, host="agy") == "{}"


def test_agy_portable_user_prompt_submit_hook(agy_library: Path, jev: dict) -> None:
    jev["responder"] = answers_for("skill-router", {"skill-router": 0.88})
    event = {
        "hook_event_name": "UserPromptSubmit",
        "prompt": "Route this request to the right skill please.",
        "cwd": str(agy_library),
    }

    matched = json.loads(js.run_hook(json.dumps(event), 2000, host="agy"))
    assert "`skill-router`" in matched["additional_context"]
    assert "read_file" in matched["additional_context"]

    jev["responder"] = answers_for("skill-router", {"skill-router": 0.2})
    assert js.run_hook(json.dumps(event), 2000, host="agy") == ""


def test_agy_auto_on_off_preserves_sibling_hooks_and_rejects_local_scope(
    agy_library: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = js.settings_files(agy_library, host="agy")
    user_hooks = files["user"]
    user_hooks.parent.mkdir(parents=True, exist_ok=True)
    sibling = {
        "user-prompt-submit": {
            "PreInvocation": [{"type": "command", "command": "echo sibling"}]
        }
    }
    user_hooks.write_text(json.dumps(sibling, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(SystemExit) as bad_scope:
        js.main(
            [
                "--host",
                "agy",
                "--project",
                str(agy_library),
                "auto",
                "on",
                "--scope",
                "local",
            ]
        )
    assert bad_scope.value.code == 2

    # Default scope on agy is project (.agents/hooks.json)
    js.main(
        [
            "--host",
            "agy",
            "--project",
            str(agy_library),
            "--provider",
            "gemini",
            "--model",
            "gemini-decision-2",
            "auto",
            "on",
        ]
    )
    proj_data = json.loads(files["project"].read_text(encoding="utf-8"))
    cmd = proj_data["skill-router"]["PreInvocation"][0]["command"]
    assert "--host=agy" in cmd
    assert "--provider=gemini" in cmd
    assert "--model=gemini-decision-2" in cmd
    assert cmd.endswith(" hook")
    assert js.auto_enabled(files["project"], host="agy") is True

    # Enable user scope too, then clear all scopes with `auto off`
    js.main(
        [
            "--host",
            "agy",
            "--project",
            str(agy_library),
            "auto",
            "on",
            "--scope",
            "user",
        ]
    )
    assert js.auto_enabled(user_hooks, host="agy") is True
    assert "user-prompt-submit" in json.loads(user_hooks.read_text(encoding="utf-8"))

    js.main(["--host", "agy", "--project", str(agy_library), "auto", "off"])
    assert js.auto_enabled(files["project"], host="agy") is False
    assert js.auto_enabled(user_hooks, host="agy") is False
    assert json.loads(user_hooks.read_text(encoding="utf-8")) == sibling
    assert "automatic routing: OFF" in capsys.readouterr().out


def test_setup_via_symlinked_gemini_plugin_installs_under_gemini_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    plugin_scripts = (
        repo / "plugins" / "skill-router" / "skills" / "skill-router" / "scripts"
    )
    plugin_scripts.mkdir(parents=True)
    shutil.copyfile(js.__file__, plugin_scripts / "skill_router.py")

    repo_gcfg_plugins = repo / "gemini" / "config" / "plugins"
    repo_gcfg_plugins.mkdir(parents=True)
    (repo_gcfg_plugins / "skill-router").symlink_to(repo / "plugins" / "skill-router")

    repo_claude = repo / "claude"
    repo_claude.mkdir(parents=True)

    home = tmp_path / "home"
    gemini_home = home / ".gemini"
    gemini_home.mkdir(parents=True)
    (gemini_home / "config").symlink_to(repo / "gemini" / "config")
    claude_home = home / ".claude"
    claude_home.symlink_to(repo_claude)

    invoked = (
        gemini_home
        / "config"
        / "plugins"
        / "skill-router"
        / "skills"
        / "skill-router"
        / "scripts"
        / "skill_router.py"
    )
    sub_env = os.environ.copy()
    sub_env.pop("SKILL_ROUTER_HOME", None)
    sub_env.pop("SKILL_ROUTER_HOST", None)
    for marker in js.AGY_ENV_MARKERS:
        sub_env.pop(marker, None)
    sub_env["GEMINI_HOME"] = str(gemini_home)
    sub_env["CLAUDE_CONFIG_DIR"] = str(claude_home)
    sub_env["CLAUDECODE"] = "1"

    done = subprocess.run(
        [sys.executable, str(invoked), "setup"],
        capture_output=True,
        text=True,
        env=sub_env,
        cwd=str(tmp_path),
        timeout=30,
    )

    expected = gemini_home / "skill-router" / "skill_router.py"
    assert done.returncode == 0, done.stderr
    assert f"installed: {expected}" in done.stdout
    assert expected.is_file()
    assert not (claude_home / "skill-router" / "skill_router.py").exists()

    # Resolved targets under linked config directories still match their host.
    monkeypatch.setenv("GEMINI_HOME", str(gemini_home))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude_home))
    real_gemini_script = (
        repo / "gemini" / "config" / "plugins" / "real-plugin" / "skill_router.py"
    )
    real_claude_script = repo_claude / "skill-router" / "skill_router.py"
    assert js.resolve_host(script_path=real_gemini_script) == "agy"
    assert js.resolve_host(script_path=real_claude_script) == "claude"
