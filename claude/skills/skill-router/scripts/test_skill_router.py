# SPDX-License-Identifier: Apache-2.0
"""Offline tests for skill_router.py.

Run: uv run --with pytest pytest -q scripts/test_skill_router.py

The HTTP tests talk to a local server that speaks the System One wire format, so
the real client code (headers, timeouts, error handling) is what gets exercised.
No request leaves the machine and no API key is read.
"""

from __future__ import annotations

import json
import stat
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
    """Serve System One answers from a responder; record every request."""
    box: dict = {
        "requests": [],
        "headers": [],
        "ports": [],
        "close": False,
        "responder": lambda payload: {},
    }

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self) -> None:  # noqa: N802 (name fixed by http.server)
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            box["requests"].append(payload)
            box["headers"].append(dict(self.headers))
            box["ports"].append(self.client_address[1])
            answer = box["responder"](payload)
            status = answer if isinstance(answer, int) else 200
            body = json.dumps(
                {
                    "model": "jev-test",
                    "answers": answer,
                    "usage": {"input_tokens": 10, "output_tokens": 1},
                }
            )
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
    assert len(gated) == 1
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
        .endswith("automatic routing: OFF\napi key: present")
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
