# SPDX-License-Identifier: Apache-2.0
"""Offline tests for agy_lead.py.

Run: uv run --with pytest pytest -q scripts/test_agy_lead.py

The RPC tests talk to a local server that speaks Connect JSON the way agy's shared
server does, so the real client code (headers, framing, error handling) is what gets
exercised. The server records every request it receives, which lets a test assert
that something was *not* sent. No request leaves the machine, and neither agy's
daemon file nor a real token is read.
"""

from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import re
import stat
import struct
import textwrap
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

# The module is first-party or third-party depending on the directory ruff is run
# from; a split keeps the import order valid for both.
# isort: split
import agy_lead as al

TOKEN = "tok-3f9c1e7a-5b2d-4c8e-9a61-0d4f7b2e6c15"
CONV = "11111111-2222-4333-8444-555555555555"
OTHER = "99999999-8888-4777-8666-555555555555"
WORKSPACE = "/work/repo"
LS = al.LANGUAGE_SERVER

Unary = Callable[[dict], object]
StreamScript = Callable[[dict], Iterator[object]]


@dataclass
class Recorded:
    """One request the fake server received."""

    service: str
    method: str
    body: dict
    headers: dict[str, str]


@dataclass
class FakeAgy:
    """A Connect JSON server standing in for agy's shared local server.

    `unary[method]` returns the response object, or `(status, object)` for an
    error. `streams[method]` yields message dicts, a float to sleep, or
    `("end", object)` for the end-of-stream frame.
    """

    token: str = TOKEN
    unary: dict[str, Unary] = field(default_factory=dict)
    streams: dict[str, StreamScript] = field(default_factory=dict)
    requests: list[Recorded] = field(default_factory=list)
    port: int = 0
    _server: ThreadingHTTPServer | None = None

    def methods(self) -> list[str]:
        """Names of the methods requested so far, in order."""
        return [request.method for request in self.requests]

    def bodies(self, method: str) -> list[dict]:
        """Request bodies received for one method."""
        return [r.body for r in self.requests if r.method == method]

    def start(self) -> int:
        """Listen on a free loopback port and return it."""
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *args: object) -> None:
                return

            def _reply(self, status: int, body: object, kind: str) -> None:
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self) -> None:
                _, service, method = self.path.split("/")
                raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                streaming = "connect+json" in self.headers.get("Content-Type", "")
                body = json.loads(raw[5:] if streaming else raw)
                headers = {k.lower(): v for k, v in self.headers.items()}
                fake.requests.append(Recorded(service, method, body, headers))
                if headers.get(al.TOKEN_HEADER) != fake.token:
                    self._reply(401, {"code": "unauthenticated"}, "application/json")
                    return
                if streaming:
                    self._stream(method, body)
                    return
                responder = fake.unary.get(method)
                if responder is None:
                    self._reply(404, {"code": "unimplemented"}, "application/json")
                    return
                result = responder(body)
                status, payload = result if isinstance(result, tuple) else (200, result)
                self._reply(status, payload, "application/json")

            def _stream(self, method: str, body: dict) -> None:
                self.send_response(200)
                self.send_header("Content-Type", "application/connect+json")
                self.end_headers()
                script = fake.streams.get(method)
                for item in script(body) if script else ():
                    if isinstance(item, float):
                        time.sleep(item)
                        continue
                    flags, message = (
                        (2, item[1]) if isinstance(item, tuple) else (0, item)
                    )
                    raw = json.dumps(message).encode()
                    try:
                        self.wfile.write(struct.pack(">BI", flags, len(raw)) + raw)
                        self.wfile.flush()
                    except OSError:
                        return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._server.block_on_close = False
        self.port = self._server.server_address[1]
        threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        ).start()
        return self.port

    def stop(self) -> None:
        """Stop listening."""
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()


def summary(**overrides: object) -> dict:
    """One conversation's entry of GetAllCascadeTrajectories, shaped as in agy 1.6.7."""
    base: dict = {
        "summary": "conversation title",
        "stepCount": 4,
        "trajectoryId": "e392f2a0-855a-427c-b3b5-9f6bfa93551a",
        "status": "CASCADE_RUN_STATUS_IDLE",
        "workspaces": [{"workspaceFolderAbsoluteUri": f"file://{WORKSPACE}"}],
        "lastUserInputTime": "2026-12-31T22:27:58.828729Z",
        "lastUserInputStepIndex": 2,
    }
    base.update(overrides)
    return base


def user_step(text: str, message_id: str = "") -> dict:
    """A user-input step."""
    user: dict = {"items": [{"text": text}], "userResponse": text}
    if message_id:
        user["clientMessageId"] = message_id
    return {
        "type": "CORTEX_STEP_TYPE_USER_INPUT",
        "status": "CORTEX_STEP_STATUS_DONE",
        "userInput": user,
    }


def agent_step(text: str) -> dict:
    """A model response step."""
    return {
        "type": "CORTEX_STEP_TYPE_PLANNER_RESPONSE",
        "status": "CORTEX_STEP_STATUS_DONE",
        "plannerResponse": {"response": text},
    }


def command_step(line: str, exit_code: int | None = 0) -> dict:
    """A shell command step; `exit_code` None means still running."""
    command: dict = {"commandLine": line}
    if exit_code is not None:
        command["exitCode"] = exit_code
    done = exit_code is not None
    return {
        "type": "CORTEX_STEP_TYPE_RUN_COMMAND",
        "status": f"CORTEX_STEP_STATUS_{'DONE' if done else 'RUNNING'}",
        "runCommand": command,
    }


REPLY = "Checking the lock order in store.go now."
STEPS = [
    user_step("Owner asks for the feature."),
    command_step("go test ./...", 1),
    user_step("Lead (advisor). advice: check the lock order.", "agy-lead-abc"),
    agent_step(REPLY),
]


RULE = "\u2500" * 60
SCREEN = "\n".join(
    [
        "> Owner asks for the feature.",
        "\u25cf Bash(go test ./...) (ctrl+o to expand)",
        RULE,
        "> Lead (advisor). advice: check the lock order.",
        f"  {REPLY}",
        RULE * 2,
        "> Accept-edits mode: file edits auto-approved (shift+tab to cycle)",
        RULE * 2,
        "? for shortcuts      \u25cf 1 active",
    ]
)
COMMANDS = [
    {
        "info": {"name": name, "modelFacingText": f"<{name} instructions>"},
        "title": name,
        "description": f"about {name}",
    }
    for name in ("boost", "swarm", "teamwork", "help")
]


MARK = "\x1b[94m>\x1b[39m"


def user_row(text: str) -> str:
    """A user message as agy draws it in the history: bold blue, with the mark."""
    return f"\x1b[1m\x1b[34m> {text}\x1b[0m"


@dataclass
class FakeTmux:
    """Stands in for the tmux command.

    A pane has a command and a directory, and either a fixed `screen` or a model
    of agy's screen: `history` rows, then the input box holding `draft` (wrapped
    at `wrap` columns as agy does, or a dim `placeholder`) with any `below` rows
    under it, or the rows of a `dialog` in place of the box. Typed keys go
    to the draft; Enter moves the draft into the history unless `ignore_enter`
    still has a count.
    """

    panes: dict[str, dict] = field(default_factory=dict)
    calls: list[tuple[str, ...]] = field(default_factory=list)
    hooks: dict[str, Callable[[tuple[str, ...]], tuple[int, str]]] = field(
        default_factory=dict
    )

    def render(self, pane: dict) -> str:
        """The pane's visible screen, with the colours agy uses."""
        if "screen" in pane:
            return pane["screen"]
        rows = list(pane.get("history", []))
        if pane.get("dialog"):
            rows += pane["dialog"]
        else:
            draft, hint = pane.get("draft", ""), pane.get("placeholder", "")
            wrapped = textwrap.wrap(draft, pane["wrap"]) if pane.get("wrap") else []
            first, *more = wrapped or [draft]
            tail = f" {first}" if draft else f" \x1b[90m{hint}\x1b[39m" if hint else ""
            box = [MARK + tail, *(f"  {row}" for row in more)]
            rows += [RULE * 2, *box, RULE * 2, *pane.get("below", [])]
        return "\n".join([*rows, "? for shortcuts      \u25cf 1 active"])

    def __call__(self, socket_name: str, *arguments: str) -> tuple[int, str]:
        self.calls.append((socket_name, *arguments))
        if arguments[0] in self.hooks:
            return self.hooks[arguments[0]](arguments)
        pane = self.find(arguments[arguments.index("-t") + 1])
        if pane is None:
            return 1, ""
        if arguments[0] == "display-message":
            line = arguments[-1].replace("#{pane_current_command}", pane["command"])
            line = line.replace("#{pane_current_path}", pane["path"])
            line = line.replace("#{pane_id}", pane.get("id", "%0"))
            return 0, line.replace("#{pane_pid}", str(pane.get("pid", 1))) + "\n"
        if arguments[0] == "capture-pane":
            return 0, self.render(pane)
        if arguments[0] == "send-keys" and "-l" in arguments:
            pane["draft"] = pane.get("draft", "") + arguments[-1]
            return 0, ""
        if arguments[0] == "send-keys" and arguments[-1] == "Enter":
            if pane.get("ignore_enter", 0) > 0:
                pane["ignore_enter"] -= 1
            elif pane.get("draft"):
                pane.setdefault("history", []).append(user_row(pane.pop("draft")))
            return 0, ""
        return 1, ""

    def find(self, target: str) -> dict | None:
        """The pane a target names, by its name or by its pane id."""
        if target in self.panes:
            return self.panes[target]
        return next((p for p in self.panes.values() if p.get("id") == target), None)

    def verbs(self) -> list[str]:
        """The tmux subcommands that were run, in order."""
        return [call[1] for call in self.calls]

    def typed(self) -> list[str]:
        """Every text typed literally into a pane."""
        return [
            call[-1] for call in self.calls if call[1] == "send-keys" and "-l" in call
        ]

    def enters(self) -> int:
        """How many times Enter was pressed."""
        return sum(
            call[1] == "send-keys" and call[-1] == "Enter" for call in self.calls
        )


@dataclass
class Env:
    """Everything a test needs to drive the helper against the fake server."""

    fake: FakeAgy
    home: Path
    state: Path
    ledger: Path
    daemon_file: Path
    tmux: FakeTmux = field(default_factory=FakeTmux)
    steps: list[dict] = field(default_factory=lambda: list(STEPS))
    summaries: dict[str, dict] = field(default_factory=dict)
    queued: list[dict] = field(default_factory=list)
    send_mode: str = "deliver"
    send_result: object = None
    more_steps: dict[str, list[dict]] = field(default_factory=dict)
    mirror: dict[str, str] = field(default_factory=dict)

    def steps_of(self, conversation: str) -> list[dict]:
        """The step list of one conversation; the default one has `steps`."""
        return self.steps if conversation == CONV else self.more_steps[conversation]

    def write_daemon(self, **overrides: object) -> None:
        """Rewrite the daemon file, keeping it private to the user."""
        info: dict = {
            "pid": os.getpid(),
            "port": self.fake.port,
            "csrfToken": TOKEN,
            "version": "1.6.7",
            "binaryId": "7ee7bf391f463b66",
        }
        info.update(overrides)
        self.daemon_file.write_text(json.dumps(info), encoding="utf-8")
        self.daemon_file.chmod(0o600)

    def bind(self, conversation: str = CONV, ledger: Path | None = None) -> Path:
        """Write a binding state file directly, as `bind` would."""
        target = ledger or self.ledger
        al.save_binding(
            al.Binding(
                ledger=str(target),
                conversation=conversation,
                pane="lead:0",
                workspace=WORKSPACE,
                bound_at="2027-01-01T00:00:00Z",
            )
        )
        return target

    def listing(self, body: dict) -> dict:
        """GetAllCascadeTrajectories: the summaries, with the live step count."""
        for name, entry in self.summaries.items():
            if name == CONV or name in self.more_steps:
                entry["stepCount"] = len(self.steps_of(name))
        return {"trajectorySummaries": self.summaries}

    def on_send(self, body: dict) -> object:
        """SendUserCascadeMessage: deliver, queue or silently drop the message."""
        if self.send_result is not None:
            return self.send_result
        text = "".join(str(item.get("text", "")) for item in body["items"]).strip()
        message_id = body.get("clientMessageId", "")
        if self.send_mode == "deliver":
            self.steps_of(body["cascadeId"]).append(user_step(text, message_id))
            pane = self.tmux.panes.get(self.mirror.get(body["cascadeId"], ""))
            if pane is not None:
                pane.setdefault("history", []).append(user_row(text))
        elif self.send_mode == "queue":
            payload = b"\x08\x0e" + message_id.encode() + text.encode()
            self.queued.append(
                {
                    "id": "0f0f0f0f-0000-4000-8000-000000000001",
                    "sender": "user",
                    "deliveryStrategy": body.get("deliveryStrategy"),
                    "stepPayload": base64.b64encode(payload).decode().rstrip("="),
                }
            )
        return {}

    def state_stream(self, body: dict) -> Iterator[object]:
        """StreamAgentStateUpdates: one snapshot, then the stream stays open."""
        update: dict = {"status": "CASCADE_RUN_STATUS_IDLE"}
        if self.queued:
            update["pendingAgentMessagesUpdate"] = {
                "pendingAgentMessages": list(self.queued),
                "totalLength": len(self.queued),
            }
        yield {"update": update}
        yield 3.0

    def sends(self) -> list[dict]:
        """Bodies of the send requests the server received."""
        return self.fake.bodies("SendUserCascadeMessage")

    def live_pane(self) -> dict:
        """Switch the pane from a fixed screen to the modelled, typeable one."""
        pane = self.tmux.panes["lead:0"]
        pane.pop("screen", None)
        pane["history"] = [
            user_row("Owner asks for the feature."),
            "\u25cf Bash(go test ./...) (ctrl+o to expand)",
            RULE,
            user_row("Lead (advisor). advice: check the lock order."),
            f"  {REPLY}",
        ]
        return pane

    def message_file(self, text: str) -> str:
        """Write a message body to a file and return its path."""
        path = self.ledger.parent / "message.txt"
        path.write_text(text, encoding="utf-8")
        return str(path)


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    """A fake agy home, a state directory, a fake tmux and a running fake server."""
    home = tmp_path / "agy-home"
    (home / "daemon").mkdir(parents=True)
    (home / "presence").mkdir()
    for conversation in (CONV, OTHER):
        (home / "presence" / f"{conversation}.lock").touch()
    ledger = tmp_path / "ledger.md"
    ledger.write_text("one\n", encoding="utf-8")
    fake = FakeAgy()
    fake.start()
    result = Env(
        fake, home, tmp_path / "state", ledger, home / "daemon" / "cli-server.json"
    )
    result.summaries = {
        CONV: summary(),
        OTHER: summary(
            workspaces=[{"workspaceFolderAbsoluteUri": "file:///work/other"}],
            lastUserInputTime="2026-12-30T10:00:00.000000Z",
        ),
    }
    result.tmux.panes["lead:0"] = {
        "command": "agy",
        "path": WORKSPACE,
        "screen": SCREEN,
        "id": "%7",
        "pid": 4242,
    }
    fake.unary["GetAllCascadeTrajectories"] = result.listing
    fake.unary["GetCascadeTrajectorySteps"] = lambda body: {
        "steps": result.steps_of(body["cascadeId"])[int(body.get("stepOffset", 0)) :]
    }
    fake.unary["GetSlashCommands"] = lambda body: {"commands": COMMANDS}
    fake.unary["SendUserCascadeMessage"] = result.on_send
    fake.streams["StreamAgentStateUpdates"] = result.state_stream
    monkeypatch.setenv("AGY_LEAD_AGY_HOME", str(home))
    monkeypatch.setenv("AGY_LEAD_HOME", str(tmp_path / "state"))
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid()])
    monkeypatch.setattr(al, "listener_pids", lambda port: [os.getpid()])
    # A process one above this one stands for a standalone agy started in the pane.
    monkeypatch.setattr(
        al, "parent_pid", lambda pid: {os.getpid() + 1: 4242}.get(pid, 0)
    )
    monkeypatch.setattr(al, "tmux", result.tmux)
    monkeypatch.setattr(al, "CONFIRM_SECONDS", 0.4)
    monkeypatch.setattr(al, "CONFIRM_POLL_SECONDS", 0.05)
    monkeypatch.setattr(al, "TYPE_SETTLE_SECONDS", 0.0)
    monkeypatch.setattr(al, "KEYS_CONFIRM_SECONDS", 0.4)
    monkeypatch.setattr(al, "KEYS_POLL_SECONDS", 0.05)
    monkeypatch.setattr(al, "TRANSPORT_EVERY_SECONDS", 0.0)
    result.write_daemon()
    yield result
    fake.stop()


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    """Run the CLI in process and return (exit code, stdout, stderr)."""
    capsys.readouterr()
    code = al.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def client_for(env: Env) -> al.Client:
    """A client built from the environment's daemon file."""
    return al.Client(al.load_daemon())


# --- the daemon file --------------------------------------------------------


def test_load_daemon_reads_the_fields(env: Env) -> None:
    daemon = al.load_daemon()

    assert (daemon.pid, daemon.port) == (os.getpid(), env.fake.port)
    assert (daemon.version, daemon.binary_id) == ("1.6.7", "7ee7bf391f463b66")
    assert daemon.token == TOKEN


def test_daemon_repr_hides_the_token(env: Env) -> None:
    assert TOKEN not in repr(al.load_daemon())
    assert TOKEN not in str(al.load_daemon())


@pytest.mark.parametrize("mode", [0o640, 0o604, 0o660, 0o644])
def test_daemon_file_readable_by_others_is_rejected(env: Env, mode: int) -> None:
    env.daemon_file.chmod(mode)

    with pytest.raises(al.LeadError, match="readable by other users"):
        al.load_daemon()


def test_daemon_file_owned_by_someone_else_is_rejected(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = os.geteuid() + 1
    monkeypatch.setattr(al.os, "geteuid", lambda: other)

    with pytest.raises(al.LeadError, match="not owned by this user"):
        al.load_daemon()


def test_daemon_file_that_is_a_symlink_is_rejected(env: Env, tmp_path: Path) -> None:
    real = tmp_path / "elsewhere.json"
    env.daemon_file.rename(real)
    env.daemon_file.symlink_to(real)

    with pytest.raises(al.LeadError, match="not a regular file"):
        al.load_daemon()


def test_missing_daemon_file_is_a_lead_error(env: Env) -> None:
    env.daemon_file.unlink()

    with pytest.raises(al.LeadError, match="no shared agy server"):
        al.load_daemon()


@pytest.mark.parametrize(
    "overrides",
    [
        {"port": 0},
        {"port": 70000},
        {"port": "80"},
        {"pid": -1},
        {"csrfToken": ""},
        {"csrfToken": "a\r\nx-evil: 1"},
        {"version": 7},
    ],
)
def test_malformed_daemon_file_is_rejected(env: Env, overrides: dict) -> None:
    env.write_daemon(**overrides)

    with pytest.raises(al.LeadError, match="unexpected content"):
        al.load_daemon()


def test_malformed_daemon_error_does_not_echo_the_token(env: Env) -> None:
    env.write_daemon(port="bad")

    with pytest.raises(al.LeadError) as caught:
        al.load_daemon()

    assert TOKEN not in str(caught.value)


# --- the client: allowlist, loopback, redirects, proxies ----------------------


def test_method_outside_the_allowlist_never_reaches_the_network(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = client_for(env)
    opened: list[object] = []
    real = al.http.client.HTTPConnection
    monkeypatch.setattr(
        al.http.client,
        "HTTPConnection",
        lambda *a, **k: opened.append(a) or real(*a, **k),
    )

    for service, method in [
        (LS, "CancelCascadeInvocation"),
        (LS, "HandleCascadeUserInteraction"),
        (LS, "DeleteQueuedUserInputStep"),
        ("exa.other.Service", "GetAllCascadeTrajectories"),
        ("product.v1.ConversationService", "DeleteConversation"),
    ]:
        with pytest.raises(al.LeadError, match="not an allowed call"):
            client.call(service, method, {})
        with pytest.raises(al.LeadError, match="not an allowed call"):
            list(client.stream(service, method, {}))

    assert opened == []
    assert env.fake.requests == []


def test_allowlist_is_exactly_the_documented_calls() -> None:
    assert al.ALLOWED == {
        (LS, "GetAllCascadeTrajectories"),
        (LS, "GetCascadeTrajectorySteps"),
        (LS, "GetSlashCommands"),
        (LS, "StreamAgentStateUpdates"),
        (LS, "SendUserCascadeMessage"),
    }


def test_commands_take_exactly_the_documented_arguments() -> None:
    parser = al.build_parser()
    taken = {
        name: sorted(
            option
            for a in sub._actions
            for option in (a.option_strings or [a.dest])
            if option not in ("-h", "--help")
        )
        for action in parser._subparsers._group_actions
        for name, sub in action.choices.items()
    }

    # No command names a method, a service or a conversation other than by
    # binding, so none can be pointed at another call or another conversation.
    assert taken == {
        "status": ["--ledger"],
        "tail": ["--ledger", "--max", "--since", "--width"],
        "bind": ["--conversation", "--ledger", "--pane", "--tmux-socket"],
        "send": [
            "--kind",
            "--ledger",
            "--pane",
            "--slash",
            "--text-file",
            "--tmux-socket",
            "--when",
        ],
        "watch": ["--ledger", "--once", "--pane", "--repo", "--tmux-socket"],
        "selftest": ["--model", "--yes"],
    }


def test_client_always_connects_to_loopback(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    env.write_daemon(host="203.0.113.9", address="http://203.0.113.9:1")
    hosts: list[str] = []
    real = al.http.client.HTTPConnection

    def spy(host: str, *args: object, **kwargs: object) -> object:
        hosts.append(host)
        return real(host, *args, **kwargs)

    monkeypatch.setattr(al.http.client, "HTTPConnection", spy)

    client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert hosts == ["127.0.0.1"]


def test_call_sends_the_token_header_and_connect_json(env: Env) -> None:
    result = client_for(env).call(LS, "GetAllCascadeTrajectories", {"a": 1})

    request = env.fake.requests[0]
    assert (request.service, request.method, request.body) == (
        LS,
        "GetAllCascadeTrajectories",
        {"a": 1},
    )
    assert request.headers[al.TOKEN_HEADER] == TOKEN
    assert request.headers["content-type"] == "application/json"
    assert request.headers["connect-protocol-version"] == "1"
    assert set(result) == {"trajectorySummaries"}


def test_redirect_is_not_followed(env: Env) -> None:
    elsewhere = FakeAgy()
    elsewhere.start()
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: (
        307,
        {"location": f"http://127.0.0.1:{elsewhere.port}/x/y"},
    )

    with pytest.raises(al.RpcError):
        client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert elsewhere.requests == []
    elsewhere.stop()


def test_proxy_environment_is_ignored(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    proxy = FakeAgy()
    proxy.start()
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, f"http://127.0.0.1:{proxy.port}")

    client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert proxy.requests == []
    assert len(env.fake.requests) == 1
    proxy.stop()


def test_error_response_keeps_the_code_and_drops_the_message(env: Env) -> None:
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: (
        403,
        {"code": "permission_denied", "message": f"bad token {TOKEN} for secret text"},
    )

    with pytest.raises(al.RpcError) as caught:
        client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert caught.value.code == "permission_denied"
    assert TOKEN not in str(caught.value)
    assert "secret text" not in str(caught.value)


def test_unknown_error_code_is_not_trusted(env: Env) -> None:
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: (
        500,
        {"code": f"made-up {TOKEN}"},
    )

    with pytest.raises(al.RpcError) as caught:
        client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert caught.value.code == ""
    assert TOKEN not in str(caught.value)


def test_non_json_body_is_an_rpc_error_without_the_body(env: Env) -> None:
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: (
        200,
        f"<html>{TOKEN}</html>".encode(),
    )

    with pytest.raises(al.RpcError) as caught:
        client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert TOKEN not in str(caught.value)


def test_refused_connection_is_marked_as_not_sent(env: Env) -> None:
    env.fake.stop()

    with pytest.raises(al.RpcError) as caught:
        client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert caught.value.sent is False


def test_failure_after_connecting_is_marked_as_sent(env: Env) -> None:
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: (500, b"oops")

    with pytest.raises(al.RpcError) as caught:
        client_for(env).call(LS, "GetAllCascadeTrajectories", {})

    assert caught.value.sent is True


# --- stream framing ------------------------------------------------------------


def frame(flags: int, message: object) -> bytes:
    """One Connect envelope."""
    raw = json.dumps(message).encode()
    return struct.pack(">BI", flags, len(raw)) + raw


def reader(data: bytes, chunk: int) -> Callable[[int], bytes]:
    """A read function that returns at most `chunk` bytes per call."""
    position = 0

    def read(size: int) -> bytes:
        nonlocal position
        part = data[position : position + min(size, chunk)]
        position += len(part)
        return part

    return read


@pytest.mark.parametrize("chunk", [1, 3, 7, 4096])
def test_frames_survive_split_reads(chunk: int) -> None:
    data = frame(0, {"n": 1}) + frame(0, {"n": 2}) + frame(2, {})

    frames = list(al.read_frames(reader(data, chunk)))

    assert [(flags, json.loads(raw)) for flags, raw in frames] == [
        (0, {"n": 1}),
        (0, {"n": 2}),
        (2, {}),
    ]


def test_truncated_frame_is_an_error() -> None:
    data = frame(0, {"n": 1})[:-2]

    with pytest.raises(al.RpcError):
        list(al.read_frames(reader(data, 4096)))


def test_oversized_frame_is_refused_before_reading_it() -> None:
    data = struct.pack(">BI", 0, al.MAX_FRAME_BYTES + 1) + b"x"

    with pytest.raises(al.RpcError):
        list(al.read_frames(reader(data, 4096)))


def test_stream_yields_messages_and_stops_at_end_frame(env: Env) -> None:
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(
        [{"update": {"status": "A"}}, {"update": {"status": "B"}}, ("end", {})]
    )

    messages = list(
        client_for(env).stream(LS, "StreamAgentStateUpdates", {"conversationId": CONV})
    )

    assert [m["update"] for m in messages] == [{"status": "A"}, {"status": "B"}]
    request = env.fake.requests[0]
    assert request.body == {"conversationId": CONV}
    assert request.headers["content-type"] == "application/connect+json"
    assert request.headers[al.TOKEN_HEADER] == TOKEN


def test_stream_error_frame_raises_with_the_code_only(env: Env) -> None:
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(
        [
            {"update": {}},
            ("end", {"error": {"code": "unavailable", "message": f"text {TOKEN}"}}),
        ]
    )

    with pytest.raises(al.RpcError) as caught:
        list(client_for(env).stream(LS, "StreamAgentStateUpdates", {}))

    assert caught.value.code == "unavailable"
    assert TOKEN not in str(caught.value)
    assert "text" not in str(caught.value)


def test_silent_stream_raises_stream_silent(env: Env) -> None:
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(
        [{"update": {}}, 1.5, {"update": {}}]
    )
    messages = client_for(env).stream(
        LS, "StreamAgentStateUpdates", {}, read_timeout=0.3
    )

    assert next(messages) == {"update": {}}
    with pytest.raises(al.StreamSilent):
        next(messages)


# --- lsof helpers --------------------------------------------------------------


def fake_lsof(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str) -> Path:
    """Put an `lsof` stand-in first on PATH; it appends its arguments to a log."""
    log = tmp_path / "lsof.log"
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    tool = folder / "lsof"
    tool.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n{script}\n', encoding="utf-8")
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return log


def test_lock_holders_parses_lsof_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = fake_lsof(tmp_path, monkeypatch, "printf 'p4242\\nf7\\np99\\n'")
    lock = tmp_path / "some.lock"
    lock.touch()

    assert al.lock_holders(lock) == [99, 4242]
    assert log.read_text().split() == ["-F", "p", "--", str(lock)]


def test_lock_holders_with_no_holder_is_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_lsof(tmp_path, monkeypatch, "exit 1")

    assert al.lock_holders(tmp_path / "some.lock") == []


def test_lock_holders_is_none_when_lsof_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))

    assert al.lock_holders(tmp_path / "some.lock") is None


def test_lock_holders_is_none_when_lsof_prints_garbage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_lsof(tmp_path, monkeypatch, "printf 'pabc\\n'")

    assert al.lock_holders(tmp_path / "some.lock") is None


def test_listener_pids_asks_for_the_listening_socket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = fake_lsof(tmp_path, monkeypatch, "printf 'p31\\n'")

    assert al.listener_pids(64304) == [31]
    assert log.read_text().split() == [
        "-nP",
        "-iTCP@127.0.0.1:64304",
        "-sTCP:LISTEN",
        "-F",
        "p",
    ]


# --- transport checks ----------------------------------------------------------


def test_transport_is_usable_when_every_check_passes(env: Env) -> None:
    transport = al.check_transport(CONV)

    assert transport.reason == ""
    assert transport.daemon is not None


def test_dead_server_pid_fails_the_transport(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "pid_alive", lambda pid: False)

    assert "is not running" in al.check_transport(CONV).reason


def test_port_owned_by_another_process_fails_the_transport(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "listener_pids", lambda port: [os.getpid() + 1])

    assert "another process" in al.check_transport(CONV).reason
    assert env.fake.requests == []


def test_unreadable_listener_fails_the_transport(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "listener_pids", lambda port: None)

    assert al.check_transport(CONV).reason != ""


@pytest.mark.parametrize(
    "overrides", [{"version": "1.6.8"}, {"binaryId": "0000000000000000"}]
)
def test_unconfirmed_build_fails_the_transport(env: Env, overrides: dict) -> None:
    env.write_daemon(**overrides)

    assert "not confirmed" in al.check_transport(CONV).reason


def test_build_confirmed_in_the_state_directory_is_accepted(env: Env) -> None:
    env.write_daemon(version="1.6.8", binaryId="aaaaaaaaaaaaaaaa")
    env.state.mkdir(parents=True, exist_ok=True)
    (env.state / "confirmed-builds.json").write_text(
        json.dumps([{"version": "1.6.8", "binaryId": "aaaaaaaaaaaaaaaa"}]),
        encoding="utf-8",
    )

    assert al.check_transport(CONV).reason == ""


def test_corrupt_confirmed_builds_file_adds_nothing(env: Env) -> None:
    env.write_daemon(version="1.6.8", binaryId="aaaaaaaaaaaaaaaa")
    env.state.mkdir(parents=True, exist_ok=True)
    (env.state / "confirmed-builds.json").write_text("{not json", encoding="utf-8")

    assert "not confirmed" in al.check_transport(CONV).reason


@pytest.mark.parametrize(
    ("holders", "expected"),
    [
        ("other", "standalone"),
        ("both", "more than one process"),
        ("none", "no process holds"),
        ("unknown", "could not be read"),
    ],
)
def test_lock_not_held_by_the_server_alone_fails_the_transport(
    env: Env, monkeypatch: pytest.MonkeyPatch, holders: str, expected: str
) -> None:
    me = os.getpid()
    answer = {"other": [me + 1], "both": [me, me + 1], "none": [], "unknown": None}
    monkeypatch.setattr(al, "lock_holders", lambda path: answer[holders])

    assert expected in al.check_transport(CONV).reason


def test_missing_lock_file_fails_the_transport(env: Env) -> None:
    (env.home / "presence" / f"{CONV}.lock").unlink()

    assert "no presence lock" in al.check_transport(CONV).reason


def test_lock_check_looks_at_the_bound_conversations_lock(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[Path] = []
    monkeypatch.setattr(
        al, "lock_holders", lambda path: asked.append(path) or [os.getpid()]
    )

    al.check_transport(CONV)

    assert asked == [env.home / "presence" / f"{CONV}.lock"]


@pytest.mark.parametrize("bad", ["", "../../etc/passwd", "not-a-uuid", CONV + "/x"])
def test_conversation_id_must_be_a_uuid(env: Env, bad: str) -> None:
    with pytest.raises(al.LeadError, match="not a conversation id"):
        al.check_transport(bad)


# --- bindings ------------------------------------------------------------------


def test_binding_round_trips_and_is_private(env: Env) -> None:
    env.bind()

    binding = al.load_binding(env.ledger)

    assert (binding.conversation, binding.pane, binding.workspace) == (
        CONV,
        "lead:0",
        WORKSPACE,
    )
    files = list((env.state / "bindings").iterdir())
    assert len(files) == 1
    assert stat.S_IMODE(files[0].stat().st_mode) == 0o600


def test_each_ledger_has_its_own_binding(env: Env, tmp_path: Path) -> None:
    second = tmp_path / "second-ledger.md"
    second.touch()
    env.bind(CONV)
    env.bind(OTHER, second)

    assert al.load_binding(env.ledger).conversation == CONV
    assert al.load_binding(second).conversation == OTHER


def test_same_ledger_through_a_relative_path_is_the_same_binding(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.chdir(env.ledger.parent)

    assert al.load_binding(Path(env.ledger.name)).conversation == CONV


def test_unbound_ledger_is_a_binding_error(env: Env) -> None:
    with pytest.raises(al.LeadError) as caught:
        al.load_binding(env.ledger)

    assert caught.value.exit_code == al.EXIT_BINDING


def test_binding_file_for_another_ledger_is_not_trusted(env: Env) -> None:
    env.bind()
    path = next((env.state / "bindings").iterdir())
    data = json.loads(path.read_text())
    data["ledger"] = "/somewhere/else.md"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(al.LeadError) as caught:
        al.load_binding(env.ledger)

    assert caught.value.exit_code == al.EXIT_BINDING


# --- status ----------------------------------------------------------------------


def test_status_requires_a_ledger(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    env.bind()

    with pytest.raises(SystemExit) as caught:
        al.main(["status"])

    assert caught.value.code == 2
    assert env.fake.requests == []


def test_status_of_an_unbound_ledger_exits_with_the_binding_code(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = run(capsys, "status", "--ledger", str(env.ledger))

    assert code == al.EXIT_BINDING
    assert "bind" in err
    assert env.fake.requests == []


def test_status_reports_facts_without_conversation_text(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    code, out, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert code == 0
    assert "transport: rpc (agy 1.6.7, build 7ee7bf391f463b66)" in out
    assert f"conversation: {CONV[:8]}" in out
    assert "state: idle" in out
    assert "steps: 4" in out
    assert "conversation title" not in out
    assert "Owner asks" not in out
    assert env.fake.methods() == ["GetAllCascadeTrajectories"]


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"status": "CASCADE_RUN_STATUS_RUNNING"}, "state: running"),
        ({"notFullyIdle": True}, "state: running (background work)"),
        ({"status": "CASCADE_RUN_STATUS_CANCELING"}, "state: canceling"),
        ({"status": "SOMETHING_NEW"}, "state: unknown"),
    ],
)
def test_status_maps_the_run_state(
    env: Env, capsys: pytest.CaptureFixture[str], overrides: dict, expected: str
) -> None:
    env.bind()
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {CONV: summary(**overrides)}
    }

    _, out, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert expected in out.splitlines()


def test_status_names_the_kind_of_a_waiting_step_only(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    waiting = [
        {
            "stepIndex": 9,
            "step": {
                "requestedInteraction": {
                    "askQuestion": {"questions": [{"question": "Pick a secret letter"}]}
                }
            },
        }
    ]
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {CONV: summary(waitingSteps=waiting)}
    }

    _, out, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert "waiting: askQuestion" in out
    assert "secret letter" not in out


def test_status_says_why_rpc_is_not_used(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.write_daemon(version="1.6.8")

    code, out, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert code == 0
    assert "transport: send-keys (agy 1.6.8" in out
    assert "not confirmed" in out
    assert env.fake.requests == []


def test_status_of_a_conversation_the_server_does_not_list(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {OTHER: summary()}
    }

    code, out, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert code == 0
    assert "transport: send-keys (the shared server does not list" in out


def test_status_does_not_touch_the_conversation_when_the_lock_check_fails(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid() + 1])

    code, out, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert code == 0
    assert "transport: send-keys" in out
    assert env.fake.requests == []


# --- tail --------------------------------------------------------------------------


def test_tail_prints_steps_and_labels_who_spoke(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    code, out, _ = run(capsys, "tail", "--ledger", str(env.ledger))

    assert code == 0
    assert out.splitlines() == [
        "[0] user (owner): Owner asks for the feature.",
        "[1] command (exit 1): go test ./...",
        "[2] user (lead): Lead (advisor). advice: check the lock order.",
        f"[3] agent: {REPLY}",
    ]


def test_tail_reads_only_the_bound_conversation(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    run(capsys, "tail", "--ledger", str(env.ledger))

    assert env.fake.methods() == [
        "GetAllCascadeTrajectories",
        "GetCascadeTrajectorySteps",
    ]
    assert env.fake.bodies("GetCascadeTrajectorySteps") == [
        {"cascadeId": CONV, "stepOffset": 0}
    ]


def test_tail_since_and_max_select_the_range(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    _, since, _ = run(capsys, "tail", "--ledger", str(env.ledger), "--since", "2")
    _, last, _ = run(capsys, "tail", "--ledger", str(env.ledger), "--max", "1")

    assert [line.split("]")[0] for line in since.splitlines()] == ["[2", "[3"]
    assert last.splitlines() == [f"[3] agent: {REPLY}"]
    assert [b["stepOffset"] for b in env.fake.bodies("GetCascadeTrajectorySteps")] == [
        2,
        3,
    ]


def test_tail_labels_a_typed_lead_message_by_its_text(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    steps = [
        user_step("/boost Lead (advisor). ruling: stop."),
        user_step("Lead (advisor) is what I call you."),
        user_step("anything", "agy-lead-123"),
    ]
    env.fake.unary["GetCascadeTrajectorySteps"] = lambda body: {"steps": steps}
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {CONV: summary(stepCount=3)}
    }

    _, out, _ = run(capsys, "tail", "--ledger", str(env.ledger))

    assert [line.split(":")[0] for line in out.splitlines()] == [
        "[0] user (lead)",
        "[1] user (owner)",
        "[2] user (lead)",
    ]


def test_tail_keeps_each_step_on_one_line_and_cuts_long_text(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    steps = [
        agent_step("first line\nsecond line " + "x" * 2000),
        command_step("sleep 9", None),
    ]
    env.fake.unary["GetCascadeTrajectorySteps"] = lambda body: {"steps": steps}
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {CONV: summary(stepCount=2)}
    }

    _, out, _ = run(capsys, "tail", "--ledger", str(env.ledger), "--width", "40")

    lines = out.splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("[0] agent: first line second line xxx")
    assert lines[0].endswith("...")
    assert lines[1] == "[1] command (running): sleep 9"


def test_tail_shows_unknown_steps_by_type_only(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    steps = [
        {
            "type": "CORTEX_STEP_TYPE_GENERIC",
            "status": "CORTEX_STEP_STATUS_RUNNING",
            "generic": {"secret": "do not print"},
        }
    ]
    env.fake.unary["GetCascadeTrajectorySteps"] = lambda body: {"steps": steps}
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {CONV: summary(stepCount=1)}
    }

    _, out, _ = run(capsys, "tail", "--ledger", str(env.ledger))

    assert out.splitlines() == ["[0] generic (running)"]


def test_tail_without_rpc_reads_nothing_and_says_so(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid() + 1])

    code, out, err = run(capsys, "tail", "--ledger", str(env.ledger))

    assert code == al.EXIT_NOT_SENT
    assert out == ""
    assert "read the pane" in err
    assert env.fake.requests == []


def test_tail_of_an_unbound_ledger_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, _ = run(capsys, "tail", "--ledger", str(env.ledger))

    assert code == al.EXIT_BINDING
    assert env.fake.requests == []


# --- the token never reaches the output ---------------------------------------------


@pytest.mark.parametrize("command", ["status", "tail"])
@pytest.mark.parametrize(
    "response",
    [
        (500, {"code": "internal", "message": f"echo {TOKEN}"}),
        (500, {"code": TOKEN, "message": "x"}),
        (200, f"not json {TOKEN}".encode()),
        (200, {"trajectorySummaries": {CONV: {"status": TOKEN, "stepCount": TOKEN}}}),
        (401, {"code": "unauthenticated", "message": TOKEN}),
    ],
)
def test_token_echoed_by_the_server_is_never_printed(
    env: Env, capsys: pytest.CaptureFixture[str], command: str, response: tuple
) -> None:
    env.bind()
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: response
    env.fake.unary["GetCascadeTrajectorySteps"] = lambda body: response

    _, out, err = run(capsys, command, "--ledger", str(env.ledger))

    assert len(env.fake.requests) >= 1
    assert TOKEN not in out
    assert TOKEN not in err


def test_token_inside_a_step_is_redacted_by_tail(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    steps = [agent_step(f"the header value is {TOKEN} here")]
    env.fake.unary["GetCascadeTrajectorySteps"] = lambda body: {"steps": steps}
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {CONV: summary(stepCount=1)}
    }

    _, out, err = run(capsys, "tail", "--ledger", str(env.ledger))

    assert "the header value is [redacted] here" in out
    assert TOKEN not in out + err


def test_unexpected_exception_does_not_print_the_token(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()

    def boom(*args: object, **kwargs: object) -> object:
        raise RuntimeError(f"internal detail {TOKEN}")

    monkeypatch.setattr(al, "list_summaries", boom)

    code, out, err = run(capsys, "status", "--ledger", str(env.ledger))

    assert code != 0
    assert TOKEN not in out + err


# --- matching a conversation to what the pane shows ---------------------------------


def screen_of(*lines: str) -> str:
    """A pane capture: the given lines above agy's input box."""
    box = [RULE * 2, "> Accept-edits mode: file edits auto-approved", RULE * 2]
    return "\n".join([*lines, *box, "? for shortcuts"])


def test_screen_with_the_last_user_message_matches() -> None:
    assert al.match_screen(SCREEN, STEPS) == "match"


def test_screen_without_user_messages_matches_on_recent_agent_text() -> None:
    steps = [*STEPS, agent_step("The lock order is wrong in three places, fixing.")]
    screen = screen_of("  The lock order is wrong in three places, fixing.")

    assert al.match_screen(screen, steps) == "match"


def test_wrapped_and_decorated_text_still_matches() -> None:
    steps = [agent_step("**Result**: the `flush()` call must come before the unlock.")]
    screen = screen_of(
        "  \u2502 Result: the flush() call must come",
        "  \u2502   before the unlock.",
    )

    assert al.match_screen(screen, steps) == "match"


def test_link_in_a_reply_is_compared_by_its_text() -> None:
    reply = (
        "The line was appended to [ledger.md](file:///work/repo/ledger.md) just now."
    )
    steps = [user_step("Owner asks for the feature."), agent_step(reply)]
    screen = screen_of(
        "> Owner asks for the feature.",
        "  The line was appended to ledger.md just now.",
    )

    assert al.match_screen(screen, steps, strict=True) == "match"


def test_screen_showing_a_user_message_of_another_conversation_is_a_mismatch() -> None:
    screen = screen_of(
        "> Owner asks for the feature.",
        "  Working on it.",
        "> Please review the migration script instead.",
    )

    assert al.match_screen(screen, STEPS) == "mismatch"


def test_draft_in_the_input_box_is_not_a_user_message() -> None:
    lines = SCREEN.splitlines()
    lines[6] = "> something the owner is still typing right now"

    assert al.match_screen("\n".join(lines), STEPS) == "match"


def test_empty_input_box_is_the_bare_mark_and_is_not_a_user_message() -> None:
    foreign = "\n".join(
        [
            "> A request that belongs to some other conversation.",
            RULE * 2,
            ">",
            RULE * 2,
        ]
    )
    newest = "> Lead (advisor). advice: check the lock order."
    own = "\n".join([newest, RULE * 2, ">", RULE * 2])

    assert al.match_screen(foreign, STEPS) == "mismatch"
    assert al.match_screen(own, STEPS) == "match"


def test_slash_command_before_the_label_on_screen_still_matches() -> None:
    steps = [
        user_step("Lead (advisor). ruling: stop and re-read the brief, section two.")
    ]
    screen = screen_of(
        "> /boost Lead (advisor). ruling: stop and re-read the brief, section two."
    )

    assert al.match_screen(screen, steps) == "match"


def test_long_user_message_cut_by_the_pane_width_still_matches() -> None:
    steps = [user_step("Lead (advisor). ruling: " + "word " * 80)]
    screen = screen_of("> Lead (advisor). ruling: " + "word " * 12)

    assert al.match_screen(screen, steps) == "match"


def test_screen_with_nothing_recognisable_is_undecidable() -> None:
    screen = screen_of("  + added line", "  - removed line", "  @@ -1,4 +1,4 @@")

    assert al.match_screen(screen, STEPS) == "undecidable"


def test_short_common_text_does_not_count_as_a_match() -> None:
    steps = [agent_step("Done."), agent_step("OK")]
    screen = screen_of("  Done.", "  OK")

    assert al.match_screen(screen, steps) == "undecidable"


def test_only_recent_steps_are_used_for_agent_text() -> None:
    old = agent_step("A very distinctive sentence from long ago in this conversation.")
    steps = [
        old,
        *[agent_step(f"Later reply number {n} with enough text.") for n in range(20)],
    ]
    screen = screen_of(
        "  A very distinctive sentence from long ago in this conversation."
    )

    assert al.match_screen(screen, steps) == "undecidable"


# --- bind ------------------------------------------------------------------------------


def bind_args(env: Env, conversation: str = CONV, pane: str = "lead:0") -> list[str]:
    """Arguments of a bind command for the environment's ledger."""
    return [
        "bind",
        "--conversation",
        conversation,
        "--pane",
        pane,
        "--ledger",
        str(env.ledger),
    ]


def test_bind_records_the_conversation_for_the_ledger(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, *bind_args(env))

    binding = al.load_binding(env.ledger)
    assert code == 0
    assert f"bound {CONV[:8]}" in out
    assert (binding.conversation, binding.pane, binding.workspace) == (
        CONV,
        "lead:0",
        WORKSPACE,
    )
    assert binding.pending == []


def test_bind_runs_the_lock_check_before_any_call(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid() + 1])

    code, _, err = run(capsys, *bind_args(env))

    assert code == al.EXIT_BINDING
    assert "standalone" in err
    assert env.fake.requests == []
    assert not (env.state / "bindings").exists()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("unlisted", "does not list"),
        ("not-agy", "not running agy"),
        ("other-dir", "not a workspace"),
        ("no-dir", "not a workspace"),
        ("no-pane", "could not be read"),
        ("mismatch", "not in the bound conversation"),
        ("undecidable", "nothing on the pane identifies"),
        ("twin", "same last user message"),
    ],
)
def test_bind_refuses_when_a_check_fails(
    env: Env, capsys: pytest.CaptureFixture[str], change: str, expected: str
) -> None:
    pane = env.tmux.panes["lead:0"]
    if change == "unlisted":
        del env.summaries[CONV]
        env.fake.unary["GetAllCascadeTrajectories"] = lambda body: {
            "trajectorySummaries": env.summaries
        }
    elif change == "not-agy":
        pane["command"] = "zsh"
    elif change == "other-dir":
        pane["path"] = "/somewhere/else"
    elif change == "no-dir":
        pane["path"] = ""
        env.summaries[CONV]["workspaces"] = [
            {"workspaceFolderAbsoluteUri": f"file://{os.getcwd()}"},
            {"workspaceFolderAbsoluteUri": "vscode-remote://host/work/repo"},
        ]
    elif change == "no-pane":
        env.tmux.panes.clear()
    elif change == "mismatch":
        pane["screen"] = screen_of(
            "> A request that belongs to some other conversation."
        )
    elif change == "undecidable":
        pane["screen"] = screen_of("  nothing useful")
    elif change == "twin":
        env.summaries[OTHER] = summary()

    code, _, err = run(capsys, *bind_args(env))

    assert code == al.EXIT_BINDING
    assert expected in err
    assert not (env.state / "bindings").exists()
    assert env.sends() == []


def test_bind_accepts_the_same_last_message_time_in_another_workspace(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.summaries[OTHER]["lastUserInputTime"] = env.summaries[CONV]["lastUserInputTime"]

    code, _, _ = run(capsys, *bind_args(env))

    assert code == 0


def test_bind_resolves_the_pane_directory_before_comparing(
    env: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    real = tmp_path / "real-workspace"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    env.summaries[CONV]["workspaces"] = [
        {"workspaceFolderAbsoluteUri": f"file://{link}"}
    ]
    env.tmux.panes["lead:0"]["path"] = str(real)

    code, _, _ = run(capsys, *bind_args(env))

    assert code == 0


@pytest.mark.parametrize("pane", ["-t", "--evil", "", "a b", "x;y"])
def test_bind_rejects_a_pane_name_tmux_could_read_as_an_option(
    env: Env, capsys: pytest.CaptureFixture[str], pane: str
) -> None:
    try:
        code: object = al.main(bind_args(env, pane=pane))
    except SystemExit as stop:
        code = stop.code

    assert code not in (0, None)
    assert env.tmux.calls == []
    assert not (env.state / "bindings").exists()


def test_bind_keeps_the_tmux_socket_for_later_commands(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, _ = run(capsys, *bind_args(env), "--tmux-socket", "scratch")

    assert code == 0
    assert al.load_binding(env.ledger).tmux_socket == "scratch"
    assert {call[0] for call in env.tmux.calls} == {"scratch"}


# --- send over RPC -----------------------------------------------------------------------


def send_args(env: Env, text: str = "check the lock order", *extra: str) -> list[str]:
    """Arguments of a send command for the environment's ledger."""
    base = ["send", "--ledger", str(env.ledger), "--kind", "ruling", "--slash", "boost"]
    return [*base, "--text-file", env.message_file(text), *extra]


def test_send_delivers_and_reports_the_step(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    code, out, _ = run(capsys, *send_args(env))

    assert code == 0
    assert out.strip() == "accepted step=4"
    assert len(env.sends()) == 1


def test_send_request_has_exactly_the_documented_fields(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    run(capsys, *send_args(env))

    body = env.sends()[0]
    assert set(body) == {"cascadeId", "items", "deliveryStrategy", "clientMessageId"}
    assert body["cascadeId"] == CONV
    assert body["deliveryStrategy"] == "MESSAGE_DELIVERY_STRATEGY_WHEN_IDLE"
    assert body["clientMessageId"].startswith("agy-lead-")
    assert body["items"] == [
        {"item": {"slashCommand": {"info": COMMANDS[0]["info"]}}},
        {"text": " Lead (advisor). ruling: check the lock order"},
    ]


def test_send_when_next_asks_for_the_next_invocation(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    run(capsys, *send_args(env, "stop", "--when", "next"))

    assert (
        env.sends()[0]["deliveryStrategy"]
        == "MESSAGE_DELIVERY_STRATEGY_NEXT_INVOCATION"
    )


def test_send_advice_is_labelled_as_not_a_ruling(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    args = send_args(env, "consider a table test")
    args[args.index("ruling")] = "advice"

    run(capsys, *args)

    text = env.sends()[0]["items"][1]["text"]
    assert text == " Lead (advisor). advice, not a ruling: consider a table test"


def test_send_keeps_a_multi_line_body(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    code, _, _ = run(capsys, *send_args(env, "first finding\n\nsecond finding\n"))

    assert code == 0
    assert env.sends()[0]["items"][1]["text"] == (
        " Lead (advisor). ruling: first finding\n\nsecond finding"
    )


def test_send_asks_for_slash_commands_of_the_conversations_workspaces(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    run(capsys, *send_args(env))

    assert env.fake.bodies("GetSlashCommands") == [
        {"cascadeId": CONV, "workspaceUris": [f"file://{WORKSPACE}"]}
    ]


def test_send_of_a_queued_message_reports_queued_and_does_not_resend(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "queue"
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_RUNNING"

    code, out, _ = run(capsys, *send_args(env))

    pending = al.load_binding(env.ledger).pending
    assert code == 0
    assert out.strip() == "accepted queued"
    assert len(env.sends()) == 1
    assert [entry.state for entry in pending] == ["queued"]
    assert pending[0].id == env.sends()[0]["clientMessageId"]


def test_queued_entry_of_another_sender_or_message_does_not_count(env: Env) -> None:
    env.bind()
    session = al.open_session(al.load_binding(env.ledger))
    mine = base64.b64encode(b"\x08\x0eagy-lead-mine the text").decode()
    other = base64.b64encode(b"\x08\x0eagy-lead-other the text").decode()
    env.queued.append({"id": "x", "sender": f"{CONV}/task-3", "stepPayload": mine})
    env.queued.append({"id": "y", "sender": "user", "stepPayload": other})
    env.queued.append({"id": "z", "sender": "user", "stepPayload": "!!not base64!!"})

    without_mine = al.queued_message_ids(session, {"agy-lead-mine"})
    env.queued.append({"id": "w", "sender": "user", "stepPayload": mine})
    with_mine = al.queued_message_ids(session, {"agy-lead-mine"})

    assert (without_mine, with_mine) == (set(), {"agy-lead-mine"})


def test_send_that_cannot_be_confirmed_is_uncertain_and_not_resent(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "drop"

    code, out, err = run(capsys, *send_args(env))

    assert code == al.EXIT_UNCERTAIN
    assert out == ""
    assert "do not resend" in err
    assert len(env.sends()) == 1
    assert env.tmux.verbs().count("send-keys") == 0
    assert [e.state for e in al.load_binding(env.ledger).pending] == ["unknown"]


@pytest.mark.parametrize(
    ("screen", "expected"),
    [
        (
            screen_of("> A request that belongs to some other conversation."),
            "not in the bound",
        ),
        (screen_of("  nothing useful"), "nothing on the pane identifies"),
    ],
)
def test_send_with_a_stale_binding_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str], screen: str, expected: str
) -> None:
    env.bind()
    env.tmux.panes["lead:0"]["screen"] = screen

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_BINDING
    assert expected in err
    assert env.sends() == []
    assert "GetSlashCommands" not in env.fake.methods()


def test_send_after_a_fork_twin_appears_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.summaries[OTHER] = summary()

    code, _, _ = run(capsys, *send_args(env))

    assert code == al.EXIT_BINDING
    assert env.sends() == []


def test_send_to_an_unbound_ledger_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, _ = run(capsys, *send_args(env))

    assert code == al.EXIT_BINDING
    assert env.fake.requests == []
    assert env.tmux.calls == []


def test_send_uses_the_binding_of_the_named_ledger_only(
    env: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    second = tmp_path / "second-ledger.md"
    second.touch()
    env.bind(CONV)
    env.bind(OTHER, second)

    run(capsys, *send_args(env))

    assert [body["cascadeId"] for body in env.sends()] == [CONV]


@pytest.mark.parametrize("missing", ["--kind", "--slash", "--ledger", "--text-file"])
def test_send_without_a_required_part_is_a_usage_error(
    env: Env, capsys: pytest.CaptureFixture[str], missing: str
) -> None:
    env.bind()
    args = send_args(env)
    index = args.index(missing)
    del args[index : index + 2]

    with pytest.raises(SystemExit) as caught:
        al.main(args)

    assert caught.value.code == 2
    assert env.fake.requests == []


@pytest.mark.parametrize(
    "value", [("--kind", "order"), ("--slash", "help"), ("--when", "now")]
)
def test_send_rejects_values_outside_the_fixed_choices(
    env: Env, capsys: pytest.CaptureFixture[str], value: tuple[str, str]
) -> None:
    env.bind()
    args = [*send_args(env), *value]

    with pytest.raises(SystemExit):
        al.main(args)

    assert env.fake.requests == []


@pytest.mark.parametrize("text", ["", "   \n\t\n"])
def test_send_with_an_empty_body_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    env.bind()

    code, _, err = run(capsys, *send_args(env, text))

    assert code == al.EXIT_NOT_SENT
    assert "empty" in err
    assert env.fake.requests == []


def test_send_with_a_slash_command_agy_does_not_offer_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.fake.unary["GetSlashCommands"] = lambda body: {"commands": COMMANDS[1:]}

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_NOT_SENT
    assert "/boost" in err
    assert env.sends() == []


def test_send_without_rpc_and_without_a_pane_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid() + 1])

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_NOT_SENT
    assert "standalone" in err
    assert env.fake.requests == []
    assert env.tmux.verbs().count("send-keys") == 0


def test_same_body_is_refused_while_it_is_still_queued(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env))

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_NOT_SENT
    assert "still queued" in err
    assert len(env.sends()) == 1


def test_same_body_can_be_sent_again_after_it_was_processed(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env))
    first = env.sends()[0]["clientMessageId"]
    env.queued.clear()
    env.steps.append(user_step("Lead (advisor). ruling: check the lock order", first))
    env.tmux.panes["lead:0"]["screen"] = screen_of(
        "> Lead (advisor). ruling: check the lock order"
    )
    env.send_mode = "deliver"

    code, out, _ = run(capsys, *send_args(env))

    assert code == 0
    assert out.strip() == "accepted step=5"
    assert al.load_binding(env.ledger).pending == []


def test_send_record_has_a_hash_and_no_text_or_token(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    run(capsys, *send_args(env, "a finding with private detail"))

    raw = (env.state / "sends.jsonl").read_text(encoding="utf-8")
    record = json.loads(raw)
    text = "Lead (advisor). ruling: a finding with private detail"
    assert record["sha256"] == hashlib.sha256(text.encode()).hexdigest()
    assert (record["conversation"], record["kind"], record["slash"]) == (
        CONV,
        "ruling",
        "boost",
    )
    assert (record["result"], record["step"]) == ("processed", 4)
    assert "private detail" not in raw
    assert TOKEN not in raw
    assert stat.S_IMODE((env.state / "sends.jsonl").stat().st_mode) == 0o600


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        ((403, {"code": "permission_denied"}), al.EXIT_NOT_SENT),
        ((404, {"code": "not_found"}), al.EXIT_NOT_SENT),
        ((400, {"code": "invalid_argument"}), al.EXIT_NOT_SENT),
        ((401, {"code": "unauthenticated"}), al.EXIT_NOT_SENT),
        ((404, {"code": "unimplemented"}), al.EXIT_NOT_SENT),
        ((500, {"code": "internal", "message": "after enqueue"}), al.EXIT_UNCERTAIN),
        ((500, {"code": "unknown"}), al.EXIT_UNCERTAIN),
        ((503, {"code": "unavailable"}), al.EXIT_UNCERTAIN),
        ((504, {"code": "deadline_exceeded"}), al.EXIT_UNCERTAIN),
        ((412, {"code": "failed_precondition"}), al.EXIT_UNCERTAIN),
        ((500, {"code": "something_new"}), al.EXIT_UNCERTAIN),
        ((502, b"<html>bad gateway</html>"), al.EXIT_UNCERTAIN),
        ((200, b"not json"), al.EXIT_UNCERTAIN),
    ],
)
def test_send_failure_is_not_sent_only_for_codes_that_prove_it(
    env: Env, capsys: pytest.CaptureFixture[str], response: tuple, expected: int
) -> None:
    env.bind()
    env.send_result = response

    code, _, _ = run(capsys, *send_args(env))

    assert code == expected
    assert len(env.sends()) == 1
    assert env.tmux.verbs().count("send-keys") == 0


def test_send_timeout_is_uncertain(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.setattr(al, "SEND_TIMEOUT_SECONDS", 0.2)

    def slow(body: dict) -> object:
        time.sleep(0.6)
        return {}

    env.fake.unary["SendUserCascadeMessage"] = slow

    code, _, _ = run(capsys, *send_args(env))

    assert code == al.EXIT_UNCERTAIN
    assert len(env.sends()) == 1


def test_failure_of_a_read_before_sending_is_not_sent(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.fake.unary["GetSlashCommands"] = lambda body: (500, {"code": "internal"})

    code, _, _ = run(capsys, *send_args(env))

    assert code == al.EXIT_NOT_SENT
    assert env.sends() == []


@pytest.mark.parametrize("mode", ["deliver", "queue", "drop"])
def test_send_never_prints_the_token(
    env: Env, capsys: pytest.CaptureFixture[str], mode: str
) -> None:
    env.bind()
    env.send_mode = mode
    env.send_result = (
        (500, {"code": "internal", "message": TOKEN}) if mode == "drop" else None
    )

    _, out, err = run(capsys, *send_args(env))

    assert TOKEN not in out + err


def test_status_counts_queued_lead_messages(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env))

    _, queued, _ = run(capsys, "status", "--ledger", str(env.ledger))
    env.queued.clear()
    env.steps.append(user_step("x", env.sends()[0]["clientMessageId"]))
    _, done, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert "queued lead messages: 1" in queued
    assert "queued lead messages: 0" in done


# --- reading agy's screen ---------------------------------------------------------------


def test_local_slash_command_on_screen_is_not_evidence_of_another_conversation() -> (
    None
):
    screen = screen_of(
        "> Lead (advisor). advice: check the lock order.",
        f"  {REPLY}",
        "> /add-dir /some/long/path/to/another/checkout/of/the/project",
    )

    assert al.match_screen(screen, STEPS) == "match"


def test_unknown_slash_message_does_not_hide_an_older_foreign_message() -> None:
    screen = screen_of(
        "> Please review the migration script instead.",
        "> /boost Lead (advisor). ruling: something sent to another conversation.",
    )

    assert al.match_screen(screen, STEPS) == "mismatch"


def test_strip_ansi_removes_colours_and_links() -> None:
    raw = "\x1b[1m\x1b[34m> hi\x1b[0m \x1b]8;;https://example.test\x07link\x1b]8;;\x07 \x1b[38;5;64mx"

    assert al.strip_ansi(raw) == "> hi link x"


TRUST_DIALOG = """Do you trust the contents of this project?
\x1b[94m> Yes, I trust this folder\x1b[39m
  No, exit
  \u2191/\u2193 navigate \u00b7 enter confirm
? for shortcuts"""
QUESTION_DIALOG = f"""{user_row("ask me something")}
Question
{RULE * 2}
Question 1/1: Pick a letter
\x1b[94m> 1. A\x1b[39m
  2. B
  \u2191/\u2193 navigate \u00b7 enter select \u00b7 esc skip
? for shortcuts"""
SETTINGS_SCREEN = f"""{user_row("an earlier request")}
  its reply
{RULE * 2}
{MARK}
{RULE * 2}
Settings
  Search:
          {RULE[:20]}
\x1b[94m> Agent Mode\x1b[39m                   accept-edits
  Shared Server                auto-start
  [1-18 of 28 items]
Keyboard: \u2191/\u2193 navigate  enter select  esc clear search/exit
? for shortcuts"""
REWIND_HINT = f"""  reply text
{RULE * 2}
{MARK}
{RULE * 2}
  press esc again to browse or rewind
? for shortcuts"""
NO_STATUS_BAR = f"""  reply text
{RULE * 2}
{MARK}
{RULE * 2}"""


def boxed(row: str) -> str:
    """A screen whose input box holds `row`."""
    return "\n".join(
        ["  reply text", RULE * 2, row, RULE * 2 + " ctx 4% " + RULE, "? for shortcuts"]
    )


@pytest.mark.parametrize(
    ("screen", "expected"),
    [
        (boxed(MARK), "empty"),
        (boxed(MARK + " "), "empty"),
        (
            boxed(
                MARK + " \x1b[90mAccept-edits mode: file edits auto-approved\x1b[39m"
            ),
            "empty",
        ),
        (boxed(MARK + " draft the owner is typing"), "text"),
        (boxed(MARK + " \x1b[90mhint\x1b[39m x"), "text"),
        (boxed(MARK + " \x1b[38;5;90mcoloured, not a hint\x1b[39m"), "text"),
        (boxed(MARK + " \x1b[90m\x1b[1mhint\x1b[0m typed after reset"), "text"),
        (boxed("> plain draft without colours"), "text"),
        (boxed(">"), "empty"),
        (TRUST_DIALOG, "absent"),
        (QUESTION_DIALOG, "absent"),
        (SETTINGS_SCREEN, "absent"),
        (REWIND_HINT, "absent"),
        (NO_STATUS_BAR, "empty"),
        ("", "absent"),
        (user_row("only a history row") + "\n? for shortcuts", "absent"),
    ],
)
def test_input_box_state(screen: str, expected: str) -> None:
    assert al.input_box(screen) == expected


def test_history_rows_with_colours_still_match(env: Env) -> None:
    pane = env.live_pane()

    view = al.read_pane("lead:0", "")

    assert view is not None
    assert "\x1b" not in view.screen
    assert al.match_screen(view.screen, STEPS) == "match"
    assert al.input_box(view.raw) == "empty"
    assert pane["history"][0].startswith("\x1b")


# --- send over send-keys, and when it may be used -------------------------------------------

LINE = "/boost Lead (advisor). ruling: check the lock order"


def no_rpc(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the lock check fail, as for a conversation a standalone agy holds."""
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid() + 1])


def test_send_falls_back_to_the_pane_when_rpc_is_not_usable(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)

    code, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == 0
    reason = "a standalone agy holds this conversation, not the shared server"
    assert out.splitlines() == [
        f"transport: send-keys (RPC is not usable ({reason}))",
        "typed",
    ]
    assert env.tmux.typed() == [LINE]
    assert env.tmux.enters() == 1
    assert env.fake.requests == []


def test_typed_line_is_the_slash_command_plus_the_text_rpc_would_send(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    run(capsys, *send_args(env, "one finding"))
    over_rpc = env.sends()[0]["items"][1]["text"]
    env.live_pane()
    no_rpc(monkeypatch)

    run(capsys, *send_args(env, "one finding"), "--pane", "lead:0")

    assert env.tmux.typed() == ["/boost" + over_rpc]


def test_keys_are_typed_literally_then_entered(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)

    run(capsys, *send_args(env), "--pane", "lead:0")

    keys = [call[1:] for call in env.tmux.calls if call[1] == "send-keys"]
    assert keys == [
        ("send-keys", "-t", "%7", "-l", LINE),
        ("send-keys", "-t", "%7", "Enter"),
    ]


@pytest.mark.parametrize(
    "code",
    [
        "unauthenticated",
        "permission_denied",
        "not_found",
        "invalid_argument",
        "unimplemented",
    ],
)
def test_rejected_send_falls_back_to_the_pane(
    env: Env, capsys: pytest.CaptureFixture[str], code: str
) -> None:
    env.bind()
    env.live_pane()
    env.send_result = (400, {"code": code})

    status, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert status == 0
    assert out.splitlines()[-1] == "typed"
    assert len(env.sends()) == 1
    assert env.tmux.typed() == [LINE]


def test_refused_connection_on_send_falls_back_to_the_pane(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.live_pane()

    def stop_then_fail(body: dict) -> object:
        env.fake.stop()
        return {"commands": COMMANDS}

    env.fake.unary["GetSlashCommands"] = stop_then_fail

    status, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert status == 0
    assert out.splitlines()[-1] == "typed"
    assert env.sends() == []


@pytest.mark.parametrize(
    "response",
    [
        (500, {"code": "internal"}),
        (500, {"code": "unknown"}),
        (503, {"code": "unavailable"}),
        (504, {"code": "deadline_exceeded"}),
        (500, {"code": "brand_new_code"}),
        (502, b"<html>"),
        (200, b"not json"),
    ],
)
def test_uncertain_send_never_falls_back_to_the_pane(
    env: Env, capsys: pytest.CaptureFixture[str], response: tuple
) -> None:
    env.bind()
    env.live_pane()
    env.send_result = response

    code, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_UNCERTAIN
    assert len(env.sends()) == 1
    assert env.tmux.verbs().count("send-keys") == 0


def test_unconfirmed_send_never_falls_back_to_the_pane(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.live_pane()
    env.send_mode = "drop"

    code, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_UNCERTAIN
    assert env.tmux.verbs().count("send-keys") == 0


def test_stale_binding_never_falls_back_to_the_pane(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    pane = env.live_pane()
    pane["history"] = [user_row("A request that belongs to some other conversation.")]

    code, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_BINDING
    assert env.sends() == []
    assert env.tmux.verbs().count("send-keys") == 0


def test_same_message_still_pending_is_not_typed_either(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env))
    env.live_pane()
    no_rpc(monkeypatch)

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_NOT_SENT
    assert "still queued" in err
    assert env.tmux.verbs().count("send-keys") == 0


def keys_refusal(env: Env, change: str) -> list[str]:
    """Arrange one reason for the send-keys path to refuse; return extra arguments."""
    pane = env.live_pane()
    extra: list[str] = []
    if change == "not-agy":
        pane["command"] = "zsh"
    elif change == "draft":
        pane["draft"] = "the owner is typing"
    elif change == "dialog":
        pane["dialog"] = ["Question 1/1: Pick", "\x1b[94m> 1. A\x1b[39m", "  2. B"]
    elif change == "settings":
        pane["below"] = ["Settings", "  Search:", "Keyboard: \u2191/\u2193 navigate"]
    elif change == "gone":
        env.tmux.panes.clear()
    elif change == "interrupt":
        extra = ["--when", "next"]
    return extra


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("not-agy", "not running agy"),
        ("draft", "input line is not empty"),
        ("dialog", "input box is not visible"),
        ("settings", "input box is not visible"),
        ("gone", "could not be read"),
        ("interrupt", "cannot interrupt"),
    ],
)
def test_send_keys_types_nothing_unless_every_condition_holds(
    env: Env,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    change: str,
    expected: str,
) -> None:
    env.bind()
    extra = keys_refusal(env, change)
    no_rpc(monkeypatch)

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0", *extra)

    assert code == al.EXIT_NOT_SENT
    assert expected in err
    assert env.tmux.verbs().count("send-keys") == 0


def test_send_keys_refuses_a_multi_line_body(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)

    code, _, err = run(capsys, *send_args(env, "first\nsecond"), "--pane", "lead:0")

    assert code == al.EXIT_NOT_SENT
    assert "one line" in err
    assert env.tmux.verbs().count("send-keys") == 0


def test_placeholder_in_the_input_box_does_not_block_typing(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()["placeholder"] = "Accept-edits mode: file edits auto-approved"
    no_rpc(monkeypatch)

    code, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == 0
    assert env.tmux.typed() == [LINE]


def test_enter_is_pressed_once_more_and_the_text_is_never_retyped(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()["ignore_enter"] = 1
    no_rpc(monkeypatch)

    code, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == 0
    assert out.splitlines()[-1] == "typed"
    assert env.tmux.typed() == [LINE]
    assert env.tmux.enters() == 2


def test_text_that_stays_in_the_input_line_is_reported_as_uncertain(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()["ignore_enter"] = 99
    no_rpc(monkeypatch)

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_UNCERTAIN
    assert "do not retype" in err
    assert env.tmux.typed() == [LINE]
    assert env.tmux.enters() == 2


def test_unbound_ledger_with_a_pane_uses_send_keys(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.live_pane()

    code, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == 0
    assert out.splitlines()[0].startswith(
        "transport: send-keys (this ledger is not bound"
    )
    assert env.tmux.typed() == [LINE]
    assert env.fake.requests == []


def test_unbound_send_uses_the_given_tmux_socket(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.live_pane()

    run(capsys, *send_args(env), "--pane", "lead:0", "--tmux-socket", "scratch")

    assert {call[0] for call in env.tmux.calls} == {"scratch"}


def test_pane_other_than_the_bound_one_sends_nothing(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.live_pane()
    env.tmux.panes["other:1"] = dict(env.tmux.panes["lead:0"])

    code, _, err = run(capsys, *send_args(env), "--pane", "other:1")

    assert code == al.EXIT_BINDING
    assert "not the pane" in err
    assert env.fake.requests == []
    assert env.tmux.verbs().count("send-keys") == 0


@pytest.mark.parametrize("pane", ["a b", "x;y", ""])
def test_send_rejects_a_pane_name_tmux_could_misread(
    env: Env, capsys: pytest.CaptureFixture[str], pane: str
) -> None:
    code, _, _ = run(capsys, *send_args(env), "--pane", pane)

    assert code != 0
    assert env.tmux.calls == []


def test_send_keys_record_names_the_transport_and_holds_no_text(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)

    run(capsys, *send_args(env, "private detail here"), "--pane", "lead:0")

    raw = (env.state / "sends.jsonl").read_text(encoding="utf-8")
    records = [json.loads(line) for line in raw.splitlines()]
    assert [r["result"] for r in records] == ["typed-unconfirmed", "typed"]
    assert {r["transport"] for r in records} == {"send-keys"}
    assert {r["ledger"] for r in records} == {str(env.ledger)}
    assert "private detail" not in raw
    assert TOKEN not in raw


def test_rpc_record_names_its_transport(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()

    run(capsys, *send_args(env))

    record = json.loads((env.state / "sends.jsonl").read_text(encoding="utf-8"))
    assert record["transport"] == "rpc"


def test_trailing_semicolon_is_escaped_for_tmux(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)

    run(capsys, *send_args(env, "run make test;"), "--pane", "lead:0")

    assert env.tmux.typed() == ["/boost Lead (advisor). ruling: run make test\\;"]


def test_failed_typing_is_uncertain_and_enter_is_not_pressed(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)
    real = env.tmux

    def failing(socket_name: str, *arguments: str) -> tuple[int, str]:
        if arguments[0] == "send-keys":
            real.calls.append((socket_name, *arguments))
            return 1, ""
        return real(socket_name, *arguments)

    monkeypatch.setattr(al, "tmux", failing)

    code, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_UNCERTAIN
    assert real.enters() == 0


# --- watch ---------------------------------------------------------------------------------

START = 1_800_000_000.0
HOSTED = "main=aaaaaaaa open=[7:bbbbbbbb]"
CLOCK_RE = re.compile(r" \d\d:\d\d:\d\d(?: [A-Z0-9+-]+)?:")


@dataclass
class Watching:
    """A watch under test, a settable hosting state and the lines it printed."""

    watch: al.Watch
    capsys: pytest.CaptureFixture[str]
    hosted: list[str]

    def lines(self) -> list[str]:
        """Lines printed since the last call, with the clock time removed."""
        out = self.capsys.readouterr().out
        return [CLOCK_RE.sub(":", line, count=1) for line in out.splitlines()]

    def ticks(self, *offsets: float) -> list[str]:
        """Run a tick at each offset from START and return what was printed."""
        for offset in offsets:
            self.watch.tick(START + offset)
        return self.lines()


class NoFeed:
    """Stands in for the state stream in tests that drive the watch tick by tick."""

    alive = False

    def __init__(self, client: object, conversation: str) -> None:
        self.conversation = conversation

    def stop(self) -> None:
        """Nothing runs, so nothing is stopped."""


@pytest.fixture
def watching(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> Callable[..., Watching]:
    """Build a watch on the environment's ledger and pane; `arm` it unless told not to."""
    hosted = [HOSTED]
    monkeypatch.setattr(al, "hosting_state", lambda repo: hosted[0])
    monkeypatch.setattr(al, "StateFeed", NoFeed)

    def build(bound: bool = True, armed: bool = True) -> Watching:
        if bound:
            env.bind()
        env.live_pane()
        options = al.WatchOptions(env.ledger, env.ledger.parent, "lead:0")
        result = Watching(al.Watch(options), capsys, hosted)
        if armed:
            result.watch.arm(START)
            capsys.readouterr()
            result.watch.events = 0
        return result

    return build


def test_watch_armed_line_reports_the_starting_facts(
    watching: Callable[..., Watching],
) -> None:
    w = watching(armed=False)

    w.watch.arm(START)

    facts = f"ledger lines=1; {HOSTED}; pane: input box empty; no earlier state"
    assert w.lines() == [
        f"armed: transport rpc; conversation 11111111; agy idle; steps 4; {facts}"
    ]
    assert w.watch.events == 0


def test_watch_of_an_unbound_ledger_watches_the_pane_only(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching(bound=False, armed=False)

    w.watch.arm(START)
    env.ledger.write_text("one\ntwo\n", encoding="utf-8")

    assert w.lines()[0].startswith(
        "armed: transport pane (this ledger is not bound to a conversation; run bind "
        "first); ledger lines=1;"
    )
    assert w.ticks(5) == ["ledger: two"]
    assert env.fake.requests == []


def test_watch_prints_each_new_ledger_line_once(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.ledger.write_text("one\ntwo\n" + "x" * 500 + "\n", encoding="utf-8")

    first = w.ticks(5)
    second = w.ticks(10)

    assert first == ["ledger: two", "ledger: " + "x" * 320 + "..."]
    assert second == []
    assert w.watch.events == 2


def test_watch_says_when_the_ledger_was_rewritten(
    env: Env, watching: Callable[..., Watching]
) -> None:
    env.ledger.write_text("one\ntwo\nthree\n", encoding="utf-8")
    w = watching()
    env.ledger.write_text("one\n", encoding="utf-8")

    assert w.ticks(5) == [
        "ledger: line count fell from 3 to 1; the file was rewritten, read it"
    ]


def test_watch_restart_reports_what_changed_while_unwatched(
    env: Env, watching: Callable[..., Watching]
) -> None:
    first = watching()
    first.ticks(5)
    env.ledger.write_text("one\ntwo\nthree\n", encoding="utf-8")
    first.hosted[0] = "main=cccccccc open=[]"
    env.steps.extend([user_step("Another request from the owner."), agent_step("ok")])
    again = watching(bound=False, armed=False)
    again.hosted[0] = "main=cccccccc open=[]"

    again.watch.arm(START + 125)

    lines = again.lines()
    assert lines[0].endswith("unwatched for 120s")
    assert lines[1:] == [
        "ledger (while unwatched): two",
        "ledger (while unwatched): three",
        f"hosting (while unwatched): main=cccccccc open=[] (was {HOSTED})",
        "agy (while unwatched): steps 4 -> 6",
    ]
    assert again.watch.events == 4


def test_watch_catch_up_shows_only_the_last_lines(
    env: Env, watching: Callable[..., Watching]
) -> None:
    watching().ticks(5)
    env.ledger.write_text(
        "".join(f"line {n}\n" for n in range(1, 41)), encoding="utf-8"
    )
    again = watching(bound=False, armed=False)

    again.watch.arm(START + 60)

    lines = again.lines()[1:]
    assert lines[0] == (
        "ledger while unwatched: 39 new lines, the last 12 follow; read the others in the file"
    )
    assert lines[1:] == [f"ledger (while unwatched): line {n}" for n in range(29, 41)]


def test_watch_state_is_private_and_kept_per_ledger(
    env: Env,
    capsys: pytest.CaptureFixture[str],
    watching: Callable[..., Watching],
    tmp_path: Path,
) -> None:
    watching().ticks(5)
    other = tmp_path / "other-ledger.md"
    other.write_text("a\nb\n", encoding="utf-8")
    second = al.Watch(al.WatchOptions(other, tmp_path, "lead:0"))

    second.arm(START + 50)

    files = sorted((env.state / "watch").iterdir())
    assert len(files) == 2
    assert all(stat.S_IMODE(f.stat().st_mode) == 0o600 for f in files)
    assert "ledger lines=2" in capsys.readouterr().out


def test_watch_reports_a_hosting_change(watching: Callable[..., Watching]) -> None:
    w = watching()
    w.hosted[0] = "main=dddddddd open=[7:bbbbbbbb]"

    early = w.ticks(5, 10)
    later = w.ticks(30, 60)

    assert early == []
    assert later == [f"hosting: main=dddddddd open=[7:bbbbbbbb] (was {HOSTED})"]


def test_watch_keeps_the_last_hosting_state_while_it_cannot_be_read(
    watching: Callable[..., Watching],
) -> None:
    w = watching()
    w.hosted[0] = ""
    silent = w.ticks(30)
    w.hosted[0] = HOSTED

    assert silent == []
    assert w.ticks(60) == []


def test_watch_reports_a_state_only_after_it_lasted(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_RUNNING"

    early = w.ticks(5, 10)
    held = w.ticks(15)
    env.steps.extend([command_step("make test", 0), agent_step("All tests pass now.")])
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_IDLE"
    back = w.ticks(20, 25, 30)

    assert early == []
    assert held == ["agy: running"]
    assert back == ["agy: idle (steps 4 -> 6)"]


def test_watch_treats_background_work_as_running(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.summaries[CONV]["notFullyIdle"] = True

    assert w.ticks(5, 10, 15) == ["agy: running"]


def test_short_flip_without_new_steps_prints_nothing(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_RUNNING"
    w.ticks(5)
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_IDLE"

    assert w.ticks(10, 15, 20, 25) == []


def test_short_turn_that_added_steps_is_reported_once(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_RUNNING"
    w.ticks(5)
    env.steps.extend(
        [user_step("Owner asks for one more thing."), agent_step("failed")]
    )
    env.tmux.panes["lead:0"]["history"].append(
        user_row("Owner asks for one more thing.")
    )
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_IDLE"

    assert w.ticks(10, 15, 20, 25, 30) == ["agy: ran briefly (steps 4 -> 6)"]


def test_watch_names_a_waiting_step_by_kind_only(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    question = {"askQuestion": {"questions": [{"question": "Pick a secret letter"}]}}
    env.summaries[CONV]["waitingSteps"] = [{"step": {"requestedInteraction": question}}]

    first = w.ticks(5, 10)
    env.summaries[CONV]["waitingSteps"] = []
    w.ticks(15)
    env.summaries[CONV]["waitingSteps"] = [{"step": {"requestedInteraction": question}}]
    second = w.ticks(20)

    assert first == ["agy: waiting for an answer (askQuestion)"]
    assert second == ["agy: waiting for an answer (askQuestion)"]


def test_watch_reports_a_queued_lead_message_when_agy_takes_it(
    env: Env, capsys: pytest.CaptureFixture[str], watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.send_mode = "queue"
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_RUNNING"
    run(capsys, *send_args(env))
    waiting = w.ticks(5, 10, 15)
    env.queued.clear()
    env.steps.append(user_step("x", env.sends()[0]["clientMessageId"]))

    taken = w.ticks(20, 25)

    assert waiting == ["agy: running"]
    assert taken == ["lead message: processed"]
    assert al.load_binding(env.ledger).pending == []


def test_watch_says_once_when_a_message_stays_queued_while_agy_is_idle(
    env: Env, capsys: pytest.CaptureFixture[str], watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.send_mode = "queue"
    run(capsys, *send_args(env))

    assert w.ticks(5, 10, 15, 20, 25) == [
        "lead message: still queued although agy is idle"
    ]


def test_watch_reports_a_lost_binding_once_and_its_recovery(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    pane = env.tmux.panes["lead:0"]
    kept = list(pane["history"])
    pane["history"] = [user_row("A request that belongs to some other conversation.")]

    early = w.ticks(5, 10)
    lost = w.ticks(30, 60)
    pane["history"] = kept
    back = w.ticks(90, 120)

    assert early == []
    assert lost == [
        "binding: lost (the pane shows a user message that is not in the bound conversation)"
    ]
    assert back == ["binding: matches again"]


def test_watch_does_not_call_an_unrecognisable_screen_a_lost_binding(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.tmux.panes["lead:0"]["history"] = ["  + a long diff", "  - fills the screen"]

    assert w.ticks(30, 60) == []


def test_watch_continues_on_the_pane_when_rpc_is_lost_and_says_when_it_is_back(
    env: Env, watching: Callable[..., Watching], monkeypatch: pytest.MonkeyPatch
) -> None:
    w = watching()
    monkeypatch.setattr(al, "lock_holders", lambda path: [])
    lost = w.ticks(5, 10)
    env.ledger.write_text("one\ntwo\n", encoding="utf-8")
    during = w.ticks(15)
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid()])

    back = w.ticks(20, 25)

    reason = "no process holds the conversation's lock"
    assert lost == [f"transport: rpc lost ({reason}); watching the pane only"]
    assert during == ["ledger: two"]
    assert back == ["transport: rpc again"]


def test_watch_rpc_failure_prints_the_method_and_code_only(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.fake.unary["GetAllCascadeTrajectories"] = lambda body: (
        500,
        {"code": "internal", "message": f"private text {TOKEN}"},
    )

    lines = w.ticks(5, 10)

    reason = "GetAllCascadeTrajectories failed: internal"
    assert lines == [f"transport: rpc lost ({reason}); watching the pane only"]


def test_watch_reports_a_quiet_pane_once_and_again_after_it_changed(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()

    early = w.ticks(30, 60, 85)
    quiet = w.ticks(90, 120, 200)
    env.tmux.panes["lead:0"]["draft"] = "owner types"
    w.ticks(205)
    again = w.ticks(300)

    assert early == []
    assert quiet == ["pane: quiet for 90s; input box empty"]
    assert again == ["pane: quiet for 95s; input box has text"]


def test_watch_says_once_when_the_pane_is_gone(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching(bound=False)
    env.tmux.panes.clear()

    assert w.ticks(5, 10, 15) == ["pane: gone"]


def test_watch_lines_never_carry_conversation_text(
    env: Env, capsys: pytest.CaptureFixture[str], watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_RUNNING"
    env.steps.extend(
        [user_step("SECRET-USER-TEXT is here"), agent_step("SECRET-AGENT-TEXT")]
    )
    env.live_pane()["history"].append(user_row("SECRET-USER-TEXT is here"))
    payload = base64.b64encode(b"SECRET-TASK-TEXT").decode()
    env.queued.append(
        {
            "id": "t",
            "sender": f"{CONV}/task-1",
            "content": "SECRET-TASK-TEXT",
            "stepPayload": payload,
        }
    )

    out = "\n".join(w.ticks(5, 10, 15, 30, 60, 90, 120))

    assert "agy: running" in out
    assert "SECRET" not in out
    assert TOKEN not in out


def test_watch_once_returns_after_the_first_event(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.live_pane()
    monkeypatch.setattr(al, "hosting_state", lambda repo: HOSTED)
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        if len(sleeps) == 2:
            env.ledger.write_text("one\ntwo\n", encoding="utf-8")
        if len(sleeps) > 5:
            raise AssertionError("watch --once did not stop")

    monkeypatch.setattr(al.time, "sleep", sleep)

    code, out, _ = run(
        capsys,
        "watch",
        "--ledger",
        str(env.ledger),
        "--repo",
        str(env.ledger.parent),
        "--pane",
        "lead:0",
        "--once",
    )

    assert code == 0
    assert out.splitlines()[0].startswith("armed ")
    assert out.splitlines()[1:] == ["ledger: two"]
    assert sleeps == [al.WATCH_TICK_SECONDS] * 2


@pytest.mark.parametrize("missing", ["--ledger", "--repo", "--pane"])
def test_watch_requires_a_ledger_a_repository_and_a_pane(
    env: Env, missing: str
) -> None:
    args = [
        "watch",
        "--ledger",
        str(env.ledger),
        "--repo",
        str(env.ledger.parent),
        "--pane",
        "lead:0",
    ]
    index = args.index(missing)
    del args[index : index + 2]

    with pytest.raises(SystemExit) as caught:
        al.main(args)

    assert caught.value.code == 2


def test_pending_send_written_during_a_reconcile_is_kept(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env))
    first = env.sends()[0]["clientMessageId"]
    env.queued.clear()
    env.steps.append(user_step("x", first))
    late = al.PendingSend("agy-lead-late", "f" * 64, time.time(), 4, "queued")
    real = al.queued_message_ids

    def racing(session: al.Session, wanted: set[str]) -> set[str] | None:
        other = al.load_binding(env.ledger)
        other.pending.append(late)
        al.save_binding(other)
        return real(session, wanted)

    monkeypatch.setattr(al, "queued_message_ids", racing)
    session = al.open_session(al.load_binding(env.ledger))

    done = al.reconcile_pending(session)

    assert [entry.id for entry in done] == [first]
    assert [entry.id for entry in al.load_binding(env.ledger).pending] == [
        "agy-lead-late"
    ]


def test_hosting_state_reads_main_and_the_open_pull_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "bin"
    folder.mkdir()
    for name, script in {
        "git": "echo 0123456789abcdef0123456789abcdef01234567 refs/heads/main",
        "gh": """echo '[{"number":12,"headRefOid":"feedfacecafe"},{"number":3,"headRefOid":"0a0b0c0d0e0f"}]'""",
    }.items():
        tool = folder / name
        tool.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        tool.chmod(0o755)
    monkeypatch.setenv(
        "PATH", str(folder) + os.pathsep + "/bin" + os.pathsep + "/usr/bin"
    )

    assert al.hosting_state(tmp_path) == "main=01234567 open=[12:feedface,3:0a0b0c0d]"


def test_hosting_state_is_empty_when_main_cannot_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "bin"
    folder.mkdir()
    tool = folder / "git"
    tool.write_text("#!/bin/sh\nexit 128\n", encoding="utf-8")
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", str(folder))

    assert al.hosting_state(tmp_path) == ""


# --- selftest: confirming a new agy build -----------------------------------------------------

NEW = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
SOLO = "12121212-3434-4565-8787-909090909090"
ATTACHED_PID, SOLO_PID = 40001, 40002


@dataclass
class World:
    """A fake agy installation that reacts to what selftest does.

    Starting the `attached` session makes the shared server list a new
    conversation and hold its lock; starting `standalone` creates a lock held by
    that pane's process. `flaws` switches on one fault at a time.
    """

    env: Env
    flaws: set[str] = field(default_factory=set)
    holders: dict[str, list[int]] = field(default_factory=dict)
    agy_calls: list[tuple[str, ...]] = field(default_factory=list)
    sent: int = 0
    polls_until_release: int = 2

    def workspace(self) -> Path:
        """The directory selftest runs its sessions in."""
        return self.env.state / "selftest-workspace"

    def new_session(self, arguments: tuple[str, ...]) -> tuple[int, str]:
        """tmux new-session: start one of the two throwaway TUIs."""
        name = arguments[arguments.index("-s") + 1]
        first = [user_row("Reply with the single word READY."), "  READY"]
        pane: dict = {"command": "agy", "path": str(self.workspace()), "history": first}
        if "tmux-fails" in self.flaws:
            return 1, ""
        pane["id"] = {"attached": "%11", "standalone": "%12"}[name]
        if name == "attached":
            pane["pid"] = ATTACHED_PID
            if "trust" in self.flaws:
                pane["dialog"] = ["Do you trust the contents of this project?", "> Yes"]
            if "not-agy" in self.flaws:
                pane["command"] = "zsh"
            self.env.more_steps[NEW] = [
                user_step("Reply with the single word READY."),
                agent_step("READY"),
            ]
            self.env.summaries[NEW] = summary(
                workspaces=[
                    {"workspaceFolderAbsoluteUri": f"file://{self.workspace()}"}
                ],
                lastUserInputTime="2027-01-01T00:00:00.000000Z",
            )
            self.env.mirror[NEW] = "attached"
            self.lock(
                NEW,
                [os.getpid() + 7] if "attached-lock" in self.flaws else [os.getpid()],
            )
        else:
            pane["pid"] = SOLO_PID
            self.lock(SOLO, [os.getpid()] if "solo-lock" in self.flaws else [SOLO_PID])
            if "solo-listed" in self.flaws:
                self.env.summaries[SOLO] = summary(lastUserInputTime="x")
        self.env.tmux.panes[name] = pane
        return 0, ""

    def lock(self, conversation: str, holders: list[int]) -> None:
        """Create a presence lock and say which processes hold it."""
        path = self.env.home / "presence" / f"{conversation}.lock"
        path.touch()
        self.holders[str(path)] = holders

    def kill_server(self, arguments: tuple[str, ...]) -> tuple[int, str]:
        """tmux kill-server: both panes are gone."""
        for name in ("attached", "standalone"):
            self.env.tmux.panes.pop(name, None)
        return 0, ""

    def send_keys(self, arguments: tuple[str, ...]) -> tuple[int, str]:
        """Enter on the trust prompt closes it."""
        pane = self.env.tmux.find(arguments[arguments.index("-t") + 1])
        if pane is not None:
            pane.pop("dialog", None)
        return 0, ""

    def on_send(self, body: dict) -> object:
        """The first two messages are processed at once; the third is queued."""
        self.sent += 1
        unwanted = {1: "first-drop", 3: "never-queued"}.get(self.sent) in self.flaws
        if self.sent == 1 and unwanted:
            return {}
        self.env.send_mode = "queue" if self.sent == 3 and not unwanted else "deliver"
        if "no-echo" in self.flaws:
            self.env.mirror.pop(NEW, None)
        result = self.env.on_send(body)
        text = "".join(str(item.get("text", "")) for item in body["items"])
        asked = re.search(r"(\w+) immediately followed by (\w+)", text)
        if asked and "no-reply" not in self.flaws:
            reply = asked.group(1) + asked.group(2)
            self.env.more_steps[NEW].append(agent_step(reply))
            self.env.tmux.panes["attached"]["history"].append(f"  {reply}")
        return result

    def steps(self, body: dict) -> object:
        """Reading steps a few times lets the queued message through."""
        if self.env.queued and "stuck" not in self.flaws:
            self.polls_until_release -= 1
            if self.polls_until_release <= 0:
                payload = base64.b64decode(self.env.queued.pop()["stepPayload"] + "==")
                message_id = payload[2:].split(b"Lead")[0].decode()
                self.env.more_steps[NEW].append(user_step("queued one", message_id))
        offset = int(body.get("stepOffset", 0))
        return {"steps": self.env.steps_of(body["cascadeId"])[offset:]}

    def builds(self) -> list[dict]:
        """The builds recorded as confirmed in the state directory."""
        path = self.env.state / "confirmed-builds.json"
        return json.loads(path.read_text()) if path.exists() else []

    def rpc_targets(self) -> set[str]:
        """Every conversation a per-conversation call named."""
        keys = ("cascadeId", "conversationId")
        return {r.body[k] for r in self.env.fake.requests for k in keys if k in r.body}


@pytest.fixture
def world(env: Env, monkeypatch: pytest.MonkeyPatch) -> World:
    """An unconfirmed agy build and a fake installation for selftest to probe."""
    result = World(env)
    env.write_daemon(version="1.6.8", binaryId="bbbbbbbbbbbbbbbb")
    env.tmux.hooks["new-session"] = result.new_session
    env.tmux.hooks["kill-server"] = result.kill_server
    env.tmux.hooks["send-keys"] = result.send_keys
    env.fake.unary["SendUserCascadeMessage"] = result.on_send
    env.fake.unary["GetCascadeTrajectorySteps"] = result.steps
    monkeypatch.setattr(
        al, "lock_holders", lambda path: result.holders.get(str(path), [os.getpid()])
    )
    monkeypatch.setattr(
        al, "run_agy", lambda *arguments: result.agy_calls.append(arguments) or 0
    )
    monkeypatch.setattr(al, "SELFTEST_WAIT_SECONDS", 0.5)
    monkeypatch.setattr(al, "SELFTEST_POLL_SECONDS", 0.01)
    monkeypatch.setattr(al, "SELFTEST_SETTLE_SECONDS", 0.0)
    return result


def test_selftest_confirms_a_build_when_every_check_passes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "selftest", "--yes")

    assert code == 0
    assert (
        out.splitlines()[-1]
        == "confirmed: agy 1.6.8 (build bbbbbbbbbbbbbbbb) may use RPC"
    )
    assert world.builds() == [{"version": "1.6.8", "binaryId": "bbbbbbbbbbbbbbbb"}]
    assert al.check_transport(CONV).reason == ""


def test_selftest_reports_each_check_it_passed(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = run(capsys, "selftest", "--yes")

    assert [line for line in out.splitlines() if line.startswith("ok: ")] == [
        "ok: the attached conversation's lock is held by the server alone",
        "ok: the pane matches the attached conversation",
        (
            "ok: a message sent while agy is idle is processed, and it and the "
            "reply show on the TUI"
        ),
        "ok: a message sent during a turn is queued, then processed",
        "ok: a standalone conversation is not listed and holds its own lock",
    ]


def test_selftest_without_yes_starts_nothing(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = run(capsys, "selftest")

    assert code != 0
    assert "--yes" in err
    assert world.env.tmux.calls == []
    assert world.env.fake.requests == []
    assert world.builds() == []


@pytest.mark.parametrize(
    ("flaw", "expected"),
    [
        ("tmux-fails", "tmux could not start"),
        ("not-agy", "does not match"),
        ("attached-lock", "lock is not held by the server alone"),
        ("first-drop", "was not processed"),
        ("no-echo", "do not both show on the TUI"),
        ("no-reply", "do not both show on the TUI"),
        ("never-queued", "was not queued"),
        ("stuck", "timed out waiting for the queued message"),
        ("solo-lock", "timed out waiting for the standalone conversation's lock"),
        ("solo-listed", "lists a conversation a standalone agy created"),
    ],
)
def test_selftest_does_not_confirm_when_a_check_fails(
    world: World, capsys: pytest.CaptureFixture[str], flaw: str, expected: str
) -> None:
    world.flaws.add(flaw)

    code, out, _ = run(capsys, "selftest", "--yes")

    assert code == al.EXIT_FAILED
    assert expected in out
    assert out.splitlines()[-1].startswith("not confirmed: agy 1.6.8")
    assert world.builds() == []


@pytest.mark.parametrize(
    "flaw", ["", "attached-lock", "no-echo", "stuck", "solo-listed"]
)
def test_selftest_always_removes_what_it_started(
    world: World, capsys: pytest.CaptureFixture[str], flaw: str
) -> None:
    world.flaws.add(flaw)

    run(capsys, "selftest", "--yes")

    sockets = {call[0] for call in world.env.tmux.calls}
    assert world.env.tmux.verbs()[-1] == "kill-server"
    assert len(sockets) == 1
    assert next(iter(sockets)).startswith("agy-lead-selftest-")
    assert world.env.tmux.panes.keys() == {"lead:0"}
    cleaned = {name for call in world.agy_calls for name in call[3:]}
    assert all(
        call[:3] == ("conversations", "clean", "--yes") for call in world.agy_calls
    )
    assert NEW in cleaned
    assert CONV not in cleaned
    assert OTHER not in cleaned


def test_selftest_cleans_the_standalone_conversation_too(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "selftest", "--yes")

    assert {name for call in world.agy_calls for name in call[3:]} == {NEW, SOLO}


def test_selftest_sends_only_to_the_conversation_it_created(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "selftest", "--yes")

    assert world.rpc_targets() == {NEW}
    assert len(world.env.sends()) == 3


def test_selftest_answers_the_trust_prompt_of_its_own_directory(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    world.flaws.add("trust")

    code, _, _ = run(capsys, "selftest", "--yes")

    enters = [
        c for c in world.env.tmux.calls if c[1] == "send-keys" and c[-1] == "Enter"
    ]
    assert code == 0
    assert [call[3] for call in enters] == ["attached"]


def test_selftest_runs_in_its_own_directory_and_names_the_model(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "selftest", "--yes", "--model", "some-model")

    starts = [call for call in world.env.tmux.calls if call[1] == "new-session"]
    assert [call[call.index("-c") + 1] for call in starts] == [
        str(world.workspace())
    ] * 2
    assert [call[-1].split()[:4] for call in starts] == [
        ["agy", "--server", "--model", "some-model"],
        ["agy", "--no-server", "--model", "some-model"],
    ]


def test_selftest_needs_a_running_shared_server(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "listener_pids", lambda port: [])

    code, _, err = run(capsys, "selftest", "--yes")

    assert code != 0
    assert "shared agy server" in err
    assert world.env.tmux.calls == []


def test_selftest_keeps_builds_confirmed_earlier(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    world.env.state.mkdir(parents=True, exist_ok=True)
    earlier = [{"version": "1.6.6", "binaryId": "cccccccccccccccc"}]
    (world.env.state / "confirmed-builds.json").write_text(json.dumps(earlier))

    run(capsys, "selftest", "--yes")
    run(capsys, "selftest", "--yes")

    assert world.builds() == [
        *earlier,
        {"version": "1.6.8", "binaryId": "bbbbbbbbbbbbbbbb"},
    ]


def test_selftest_never_prints_the_token(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    world.flaws.add("first-drop")

    _, out, err = run(capsys, "selftest", "--yes")

    assert TOKEN not in out + err


def test_unconfirmed_build_sends_through_the_pane(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.live_pane()
    env.write_daemon(version="1.6.8")

    code, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == 0
    assert "is not confirmed for RPC" in out.splitlines()[0]
    assert env.tmux.typed() == [LINE]
    assert env.fake.requests == []


# --- the pane match must identify the conversation, not merely resemble it ---------------------

ADVICE_ROW = "> Lead (advisor). advice: check the lock order."


def test_short_newest_row_that_is_not_the_newest_message_decides_nothing() -> None:
    screen = screen_of(ADVICE_ROW, f"  {REPLY}", "> continue")

    assert al.match_screen(screen, STEPS) == "undecidable"


def test_short_row_equal_to_the_newest_message_matches() -> None:
    steps = [*STEPS, user_step("continue")]

    assert al.match_screen(screen_of("> continue"), steps) == "match"


def test_command_that_any_conversation_could_have_run_identifies_nothing() -> None:
    steps = [
        user_step("Owner asks for the feature."),
        command_step("git status --short --branch", 0),
    ]
    screen = screen_of("\u25cf Bash(git status --short --branch) (ctrl+o to expand)")

    assert al.match_screen(screen, steps) == "undecidable"


def test_row_that_ends_right_after_the_label_identifies_nothing() -> None:
    steps = [
        user_step("Lead (advisor). advice, not a ruling: look at the parser tests.")
    ]
    screen = screen_of("> /boost Lead (advisor). advice, not a ruling:")

    assert al.match_screen(screen, steps) == "undecidable"


def test_label_alone_does_not_match_another_lead_message() -> None:
    steps = [
        user_step("Lead (advisor). advice, not a ruling: look at the parser tests.")
    ]
    screen = screen_of(
        "> Lead (advisor). advice, not a ruling: rename the helper first."
    )

    assert al.match_screen(screen, steps) == "mismatch"


def test_older_message_of_the_conversation_is_not_its_newest() -> None:
    assert (
        al.match_screen(screen_of("> Owner asks for the feature."), STEPS) == "mismatch"
    )


def test_strict_match_needs_the_newest_message_and_the_reply_to_it() -> None:
    assert al.match_screen(SCREEN, STEPS, strict=True) == "match"
    assert al.match_screen(screen_of(ADVICE_ROW), STEPS, strict=True) == "undecidable"
    assert al.match_screen(screen_of(f"  {REPLY}"), STEPS, strict=True) == "undecidable"


def test_bind_refuses_a_conversation_that_began_with_the_same_prompt(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.tmux.panes["lead:0"]["screen"] = screen_of(
        ADVICE_ROW, "  Another agent answers the same prompt in its own words."
    )

    code, _, err = run(capsys, *bind_args(env))

    assert code == al.EXIT_BINDING
    assert "nothing on the pane identifies" in err
    assert not (env.state / "bindings").exists()


def test_conversation_without_a_last_user_time_cannot_be_bound(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    del env.summaries[CONV]["lastUserInputTime"]
    del env.summaries[OTHER]["lastUserInputTime"]
    env.summaries[OTHER]["workspaces"] = env.summaries[CONV]["workspaces"]

    code, _, err = run(capsys, *bind_args(env))

    assert code == al.EXIT_BINDING
    assert "no user message to compare" in err


# --- the bound pane is the bound agy, for RPC and for typing ----------------------------------


def test_bind_stores_the_pane_id_and_process(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, *bind_args(env))

    binding = al.load_binding(env.ledger)
    assert (binding.pane, binding.pane_id, binding.pane_pid) == ("lead:0", "%7", 4242)
    assert binding.target == "%7"


def test_exact_tmux_target_is_a_valid_pane_name() -> None:
    assert al.PANE_RE.match("=lead:0")
    assert not al.PANE_RE.match("-lead")


def test_later_reads_name_the_pane_by_its_id(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, *bind_args(env))
    env.tmux.calls.clear()

    run(capsys, *send_args(env))

    targets = {call[call.index("-t") + 1] for call in env.tmux.calls}
    assert targets == {"%7"}


def test_send_refuses_when_another_agy_process_runs_in_the_pane(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, *bind_args(env))
    env.tmux.panes["lead:0"]["pid"] = 5151

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_BINDING
    assert "another agy process" in err
    assert env.sends() == []
    assert env.tmux.verbs().count("send-keys") == 0


@pytest.mark.parametrize("change", ["pid", "path"])
def test_typing_refuses_a_pane_that_is_not_the_bound_agy(
    env: Env,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    run(capsys, *bind_args(env))
    pane = env.live_pane()
    pane.update({"pid": 5151} if change == "pid" else {"path": "/work/unrelated"})
    no_rpc(monkeypatch)

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_BINDING
    assert "not the agy this ledger was bound to" in err
    assert env.tmux.verbs().count("send-keys") == 0
    assert env.fake.requests[-1].method != "SendUserCascadeMessage"


# --- Enter is pressed only on the text that was typed ---------------------------------------------


def test_enter_is_not_pressed_when_a_dialog_opened_while_typing(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    pane = env.live_pane()
    no_rpc(monkeypatch)
    real = env.tmux

    def opens_a_question(socket_name: str, *arguments: str) -> tuple[int, str]:
        result = real(socket_name, *arguments)
        if arguments[0] == "send-keys" and "-l" in arguments:
            pane["dialog"] = ["Question 1/1: Pick", "\x1b[94m> 1. A\x1b[39m", "  2. B"]
        return result

    monkeypatch.setattr(al, "tmux", opens_a_question)

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_UNCERTAIN
    assert "do not retype" in err
    assert real.typed() == [LINE]
    assert real.enters() == 0


# --- a send is remembered before it goes out ---------------------------------------------------------


def test_pending_entry_is_saved_before_the_request_is_made(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    seen: list[list[str]] = []

    def on_send(body: dict) -> object:
        seen.append([entry.id for entry in al.load_binding(env.ledger).pending])
        return env.on_send(body)

    env.fake.unary["SendUserCascadeMessage"] = on_send

    code, _, _ = run(capsys, *send_args(env))

    assert code == 0
    assert seen == [[env.sends()[0]["clientMessageId"]]]
    assert al.load_binding(env.ledger).pending == []


def test_failure_after_the_request_keeps_the_duplicate_guard(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()

    real = al.confirm_send
    calls: list[object] = []

    def broken(*args: object) -> None:
        calls.append(args)
        if len(calls) == 1:
            raise RuntimeError("disk full")
        real(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(al, "confirm_send", broken)
    first, _, err = run(capsys, *send_args(env))
    env.steps.pop()

    second, _, again = run(capsys, *send_args(env))

    assert first == al.EXIT_UNCERTAIN
    assert "do not resend" in err
    assert second == al.EXIT_NOT_SENT
    assert "still queued or unconfirmed" in again
    assert len(env.sends()) == 1


def test_rejected_send_leaves_nothing_pending(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_result = (403, {"code": "permission_denied"})

    code, _, _ = run(capsys, *send_args(env))

    assert code == al.EXIT_NOT_SENT
    assert al.load_binding(env.ledger).pending == []


def test_unwritable_record_file_does_not_fail_a_delivered_send(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    (env.state / "sends.jsonl").mkdir(parents=True)

    code, out, err = run(capsys, *send_args(env))

    assert code == 0
    assert out.strip() == "accepted step=4"
    assert "record could not be written" in err


def test_text_typed_without_confirmation_is_not_typed_again(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    pane = env.live_pane()
    pane["ignore_enter"] = 99
    no_rpc(monkeypatch)
    first, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")
    pane.update({"ignore_enter": 0, "draft": ""})

    second, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert (first, second) == (al.EXIT_UNCERTAIN, al.EXIT_NOT_SENT)
    assert "typed and is not confirmed" in err
    assert env.tmux.typed() == [LINE]


def test_confirmed_typed_text_can_be_typed_again_later(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)

    first, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")
    second, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert (first, second) == (0, 0)
    assert env.tmux.typed() == [LINE, LINE]


# --- a bind is not undone by a command that started before it ------------------------------------------


def test_update_pending_writes_nothing_after_a_rebind(env: Env) -> None:
    env.bind(CONV)
    stale = al.load_binding(env.ledger)
    env.bind(OTHER)
    late = al.PendingSend("agy-lead-late", "0" * 64, time.time(), 0, "queued")

    al.update_pending(stale, lambda stored: [*stored, late])

    current = al.load_binding(env.ledger)
    assert (current.conversation, current.pending) == (OTHER, [])


def test_bind_writes_under_the_binding_lock(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    held: list[str] = []
    real = al.binding_lock

    def spy(ledger: str) -> object:
        held.append(ledger)
        return real(ledger)

    monkeypatch.setattr(al, "binding_lock", spy)

    run(capsys, *bind_args(env))

    assert held == [str(env.ledger)]


# --- control characters are keys when typed ---------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    ["\x1b[31mred", "stop\x03\x03", "eof\x04", "kill\x15line", "nul\x00", "bell\x07"],
)
def test_control_characters_are_neither_sent_nor_typed(
    env: Env, capsys: pytest.CaptureFixture[str], body: str
) -> None:
    env.bind()
    env.live_pane()

    code, _, err = run(capsys, *send_args(env, body), "--pane", "lead:0")

    assert code == al.EXIT_NOT_SENT
    assert "control characters" in err
    assert env.fake.requests == []
    assert env.tmux.calls == []


def test_tab_is_sent_over_rpc_but_never_typed(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    over_rpc, _, _ = run(capsys, *send_args(env, "a\tb"))
    no_rpc(monkeypatch)

    typed, _, err = run(capsys, *send_args(env, "c\td"), "--pane", "lead:0")

    assert over_rpc == 0
    assert typed == al.EXIT_NOT_SENT
    assert "one line" in err
    assert env.tmux.verbs().count("send-keys") == 0


# --- smaller gaps ---------------------------------------------------------------------------------------------


def test_lock_is_checked_again_right_before_the_send(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    asked: list[Path] = []

    def holders(path: Path) -> list[int]:
        asked.append(path)
        return [os.getpid()] if len(asked) == 1 else [os.getpid() + 1]

    monkeypatch.setattr(al, "lock_holders", holders)

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_NOT_SENT
    assert "standalone" in err
    assert len(asked) == 2
    assert env.sends() == []
    assert al.load_binding(env.ledger).pending == []


def test_reconcile_reads_the_queue_before_the_steps(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env))
    env.fake.requests.clear()

    run(capsys, "status", "--ledger", str(env.ledger))

    assert env.fake.methods() == [
        "GetAllCascadeTrajectories",
        "StreamAgentStateUpdates",
        "GetCascadeTrajectorySteps",
    ]


def test_tail_removes_a_secret_before_cutting_the_text(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.steps[:] = [agent_step("x" * 10 + TOKEN + " tail")]

    _, out, _ = run(capsys, "tail", "--ledger", str(env.ledger), "--width", "20")

    assert TOKEN[:6] not in out
    assert out.startswith("[0] agent: xxxxxxxxxx[redacted")


def test_tail_drops_terminal_control_sequences(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.steps[:] = [agent_step("ok \x1b]52;c;QUJD\x07 then \x1b[2J done \x9b31m")]

    _, out, _ = run(capsys, "tail", "--ledger", str(env.ledger))

    assert not {"\x1b", "\x07", "\x9b"} & set(out)
    assert "ok" in out
    assert "done" in out


def test_second_listener_on_the_port_fails_the_transport(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        al, "listener_pids", lambda port: [os.getpid(), os.getpid() + 1]
    )

    assert "another process" in al.check_transport(CONV).reason


def test_queue_snapshot_gives_up_on_a_stream_of_empty_frames(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.setattr(al, "SNAPSHOT_TIMEOUT_SECONDS", 0.3)

    def noise(body: dict) -> Iterator[object]:
        for _ in range(200):
            yield []
            yield 0.05

    env.fake.streams["StreamAgentStateUpdates"] = noise
    session = al.open_session(al.load_binding(env.ledger))
    started = time.monotonic()

    found = al.queued_message_ids(session, {"agy-lead-x"})

    assert found is None
    assert time.monotonic() - started < 2.0


def test_second_selftest_is_refused_while_one_runs(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    world.env.state.mkdir(parents=True, exist_ok=True)
    holder = os.open(world.env.state / "selftest.lock", os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(holder, fcntl.LOCK_EX)

    code, _, err = run(capsys, "selftest", "--yes")
    os.close(holder)

    assert code != 0
    assert "another selftest is running" in err
    assert world.env.tmux.calls == []
    assert world.builds() == []


# --- the state stream: says that something changed, never what the state is ------------------------


def update(status: str, **more: object) -> dict:
    """One message of the state stream."""
    return {"update": {"status": f"CASCADE_RUN_STATUS_{status}", **more}}


def feed_events(feed: al.StateFeed, seconds: float = 2.0) -> list[tuple[str, str]]:
    """Everything a feed reports until its stream is over."""
    events: list[tuple[str, str]] = []
    deadline = time.monotonic() + seconds
    while feed.alive and time.monotonic() < deadline:
        events += feed.wait(0.05)
    return events


def test_feed_reports_each_change_of_state_once(env: Env) -> None:
    frames = [update("RUNNING")] * 40 + [update("IDLE")] * 40 + [update("RUNNING")] * 5
    frames.insert(60, update("IDLE", pendingAgentMessagesUpdate={}))
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(frames)

    events = feed_events(al.StateFeed(client_for(env), CONV))

    assert events == [
        ("status", "running"),
        ("status", "idle"),
        ("pending", ""),
        ("status", "running"),
        ("ended", ""),
    ]
    assert env.fake.bodies("StreamAgentStateUpdates")[0]["conversationId"] == CONV


def test_feed_ends_on_silence_without_reporting_a_state(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "STREAM_SILENCE_SECONDS", 0.2)
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(
        [update("RUNNING"), 1.0, update("IDLE")]
    )

    events = feed_events(al.StateFeed(client_for(env), CONV))

    assert events == [("status", "running"), ("silent", "")]


def test_feed_reports_a_stream_error_by_its_code(env: Env) -> None:
    error = {"error": {"code": "unavailable", "message": f"private {TOKEN}"}}
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter([("end", error)])

    assert feed_events(al.StateFeed(client_for(env), CONV)) == [
        ("failed", "unavailable")
    ]


def following(env: Env, capsys: pytest.CaptureFixture[str]) -> Watching:
    """A watch that follows the state stream, armed at START."""
    env.bind()
    env.live_pane()
    options = al.WatchOptions(env.ledger, env.ledger.parent, "lead:0")
    result = Watching(al.Watch(options), capsys, [HOSTED])
    result.watch.arm(START)
    capsys.readouterr()
    result.watch.events = 0
    return result


def stream_requests(env: Env) -> int:
    """How often the state stream was opened."""
    return env.fake.methods().count("StreamAgentStateUpdates")


def test_watch_reopens_a_silent_stream_and_never_calls_silence_idle(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "hosting_state", lambda repo: HOSTED)
    monkeypatch.setattr(al, "STREAM_SILENCE_SECONDS", 0.2)
    env.summaries[CONV]["status"] = "CASCADE_RUN_STATUS_RUNNING"
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(
        [update("RUNNING"), 5.0]
    )
    w = following(env, capsys)

    heard = w.watch.wait(2.0) + w.watch.wait(2.0)
    w.watch.tick(START + 20, heard)
    w.watch.tick(START + 30)
    w.watch.tick(START + 40)
    w.watch.wait(0.05)

    # Ten seconds are more than a state needs to last before it is printed.
    assert ("silent", "") in heard
    assert w.lines() == []
    assert stream_requests(env) >= 2


def test_watch_reports_a_failed_stream_once_with_the_code_only(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "hosting_state", lambda repo: HOSTED)
    error = {"error": {"code": "unavailable", "message": f"private {TOKEN}"}}
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter([("end", error)])
    w = following(env, capsys)

    first = w.watch.wait(2.0)
    w.watch.tick(START + 5, first)
    soon = stream_requests(env)
    w.watch.tick(START + 10, [("failed", "unavailable")])
    w.watch.tick(START + 40)
    w.watch.wait(2.0)

    assert w.lines() == [
        "stream: failed (unavailable); agy's state is read from the list"
    ]
    assert soon == 1
    assert stream_requests(env) == 2


def test_watch_stops_following_when_rpc_is_lost(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "hosting_state", lambda repo: HOSTED)
    w = following(env, capsys)
    feed = w.watch._feed
    monkeypatch.setattr(al, "lock_holders", lambda path: [])
    monkeypatch.setattr(al.time, "sleep", lambda seconds: None)

    w.watch.tick(START + 5)

    assert w.watch.wait(0.01) == []
    assert stream_requests(env) == 1
    assert feed is not None and feed._stopped.is_set()
    assert w.watch._feed is None


def test_watch_looks_as_soon_as_the_stream_reports_a_change(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    monkeypatch.setattr(al, "hosting_state", lambda repo: HOSTED)
    monkeypatch.setattr(al, "WATCH_MIN_TICK_SECONDS", 0.05)

    def stream(body: dict) -> Iterator[object]:
        yield update("IDLE")
        yield 0.3
        env.ledger.write_text("one\ntwo\n", encoding="utf-8")
        yield update("RUNNING")
        yield 5.0

    env.fake.streams["StreamAgentStateUpdates"] = stream
    started = time.monotonic()

    code, out, _ = run(
        capsys,
        "watch",
        "--ledger",
        str(env.ledger),
        "--repo",
        str(env.ledger.parent),
        "--pane",
        "lead:0",
        "--once",
    )

    assert code == 0
    assert out.splitlines()[1:] == ["ledger: two"]
    assert time.monotonic() - started < al.WATCH_TICK_SECONDS


def test_watch_repeats_the_lock_check_only_once_in_a_while(
    env: Env, watching: Callable[..., Watching], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "TRANSPORT_EVERY_SECONDS", 60.0)
    asked: list[Path] = []
    monkeypatch.setattr(
        al, "lock_holders", lambda path: asked.append(path) or [os.getpid()]
    )
    w = watching()
    armed = len(asked)

    w.ticks(5, 10, 15, 55)
    before = len(asked)
    w.ticks(65)

    assert (armed, before, len(asked)) == (1, 1, 2)


def test_watch_checks_the_lock_at_once_when_the_server_changed(
    env: Env, watching: Callable[..., Watching], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "TRANSPORT_EVERY_SECONDS", 60.0)
    asked: list[Path] = []
    monkeypatch.setattr(
        al, "lock_holders", lambda path: asked.append(path) or [os.getpid()]
    )
    w = watching()
    env.write_daemon(version="1.6.8")

    lines = w.ticks(5)

    assert len(asked) == 1
    assert lines[0].startswith("transport: rpc lost (agy 1.6.8")


# --- typing needs the bound conversation to be open where the pane is ------------------------


def test_runs_under_follows_the_parents(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        al, "parent_pid", lambda pid: {30: 20, 20: 10, 5: 6, 6: 5}.get(pid, 0)
    )

    assert al.runs_under(30, 10)
    assert al.runs_under(10, 10)
    assert not al.runs_under(30, 11)
    assert not al.runs_under(5, 7)


@pytest.mark.parametrize(
    ("holders", "code", "expected"),
    [
        ([], al.EXIT_BINDING, "the pane left the bound conversation"),
        ([os.getpid() + 9], al.EXIT_BINDING, "open in another agy than the pane's"),
        (None, al.EXIT_NOT_SENT, "could not be read"),
    ],
)
def test_typing_needs_the_bound_conversation_open_where_the_pane_is(
    env: Env,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    holders: list[int] | None,
    code: int,
    expected: str,
) -> None:
    env.bind()
    env.live_pane()
    monkeypatch.setattr(al, "lock_holders", lambda path: holders)

    got, out, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert got == code
    assert expected in err
    assert out == ""
    assert env.tmux.verbs().count("send-keys") == 0
    assert env.sends() == []


def test_conversation_the_pane_left_is_a_stale_binding_without_a_pane_too(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.setattr(al, "lock_holders", lambda path: [])

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_BINDING
    assert "bind again" in err
    assert env.sends() == []


def test_typing_is_refused_for_an_unconfirmed_build_when_nothing_holds_the_lock(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    env.write_daemon(version="9.9.9")
    monkeypatch.setattr(al, "lock_holders", lambda path: [])

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_BINDING
    assert "no agy has the bound conversation open" in err
    assert env.tmux.verbs().count("send-keys") == 0


def test_typing_is_allowed_while_the_server_holds_the_lock_of_an_unconfirmed_build(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.live_pane()
    env.write_daemon(version="9.9.9")

    code, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == 0
    assert out.splitlines()[-1] == "typed"
    assert env.tmux.typed() == [LINE]


def test_text_typed_without_confirmation_is_not_sent_over_rpc_either(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    pane = env.live_pane()
    pane["ignore_enter"] = 99
    no_rpc(monkeypatch)
    first, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid()])

    second, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert (first, second) == (al.EXIT_UNCERTAIN, al.EXIT_NOT_SENT)
    assert "typed and is not confirmed" in err
    assert env.sends() == []


def test_nothing_is_typed_when_the_send_cannot_be_recorded(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()
    no_rpc(monkeypatch)
    monkeypatch.setattr(al, "record_send", lambda facts, entry, transport: False)

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_NOT_SENT
    assert "could not be recorded" in err
    assert env.tmux.typed() == []


def box_screen(draft: str) -> str:
    """A screen whose input box holds `draft`."""
    return FakeTmux().render({"history": [user_row("earlier")], "draft": draft})


def test_box_holds_only_the_typed_line() -> None:
    assert al.box_holds(box_screen(LINE), LINE)
    assert al.box_holds(box_screen(LINE[:40]), LINE)
    assert not al.box_holds(box_screen("the owner is typing " + LINE), LINE)
    assert not al.box_holds(box_screen("/b"), LINE)
    assert not al.box_holds(box_screen(""), LINE)
    assert not al.box_holds("no box here", LINE)


def test_enter_is_not_pressed_when_the_owner_typed_into_the_box_too(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    pane = env.live_pane()
    no_rpc(monkeypatch)

    def keys(arguments: tuple[str, ...]) -> tuple[int, str]:
        if "-l" in arguments:
            pane["draft"] = "the owner is typing " + arguments[-1]
        return 0, ""

    env.tmux.hooks["send-keys"] = keys

    code, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_UNCERTAIN
    assert env.tmux.enters() == 0


def test_second_enter_is_not_pressed_on_someone_elses_draft(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    pane = env.live_pane()
    no_rpc(monkeypatch)

    def keys(arguments: tuple[str, ...]) -> tuple[int, str]:
        if "-l" in arguments:
            pane["draft"] = arguments[-1]
        else:
            pane["draft"] = "what the owner started to write"
        return 0, ""

    env.tmux.hooks["send-keys"] = keys

    code, _, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_UNCERTAIN
    assert env.tmux.enters() == 1


# --- the pending sends stay right under a re-bind, a slow check and a failing disk -----------


def test_watch_does_not_call_an_unconfirmed_message_queued(
    env: Env, capsys: pytest.CaptureFixture[str], watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.send_mode = "drop"
    code, _, _ = run(capsys, *send_args(env))

    assert code == al.EXIT_UNCERTAIN
    assert w.ticks(5, 10, 15, 20, 25) == []


def test_status_counts_queued_and_unconfirmed_messages_apart(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env, "the first message"))
    env.send_mode = "drop"
    run(capsys, *send_args(env, "the second message"))

    _, out, _ = run(capsys, "status", "--ledger", str(env.ledger))

    assert out.splitlines()[-2:] == [
        "queued lead messages: 1",
        "unconfirmed lead messages: 1",
    ]


def test_a_message_found_queued_later_is_stored_as_queued(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "drop"
    run(capsys, *send_args(env))
    sent = al.load_binding(env.ledger).pending[0]
    payload = base64.b64encode(b"\x08\x0e" + sent.id.encode() + b"text").decode()
    env.queued.append({"id": "q", "sender": "user", "stepPayload": payload})

    run(capsys, "status", "--ledger", str(env.ledger))

    assert (sent.state, al.load_binding(env.ledger).pending[0].state) == (
        "unknown",
        "queued",
    )


def test_send_stops_when_the_ledger_was_bound_again_meanwhile(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    monkeypatch.setattr(al, "reconcile_pending", lambda session: env.bind(OTHER) and [])

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_BINDING
    assert "bound again" in err
    assert env.sends() == []
    assert al.load_binding(env.ledger).conversation == OTHER


def test_a_result_that_cannot_be_stored_is_uncertain_not_a_crash(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    real, calls = al.update_pending, []

    def full_disk(binding: al.Binding, change: Callable) -> bool:
        calls.append(1)
        if len(calls) > 1:
            raise OSError(28, "No space left on device")
        return real(binding, change)

    monkeypatch.setattr(al, "update_pending", full_disk)

    code, _, err = run(capsys, *send_args(env))

    assert code == al.EXIT_UNCERTAIN
    assert "do not resend" in err
    assert len(env.sends()) == 1


def test_binding_the_same_conversation_again_keeps_its_pending_sends(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.bind()
    env.send_mode = "queue"
    run(capsys, *send_args(env))
    again = ["--ledger", str(env.ledger), "--conversation", CONV, "--pane", "lead:0"]

    code, _, _ = run(capsys, "bind", *again)

    assert code == 0
    assert [e.state for e in al.load_binding(env.ledger).pending] == ["queued"]


# --- what the watch prints and keeps running ---------------------------------------------------


def test_watch_prints_ledger_lines_without_terminal_controls_or_the_token(
    env: Env, watching: Callable[..., Watching]
) -> None:
    w = watching()
    env.ledger.write_text(f"one\n\x1b[2Jwiped {TOKEN} end\n", encoding="utf-8")

    printed = w.ticks(5)

    assert printed == ["ledger: [2Jwiped [redacted] end"]


def test_feed_ends_at_the_next_message_once_stopped(env: Env) -> None:
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(
        [update("RUNNING"), 0.3, update("IDLE"), 5.0]
    )
    feed = al.StateFeed(client_for(env), CONV)
    first = feed.wait(2.0)

    feed.stop()
    feed._thread.join(3.0)

    assert first == [("status", "running")]
    assert not feed._thread.is_alive()
    assert feed.wait(0.01) == []


def test_feed_reports_a_frame_it_cannot_take_as_a_failure(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*arguments: object) -> Iterator[dict]:
        raise RecursionError
        yield {}

    client = client_for(env)
    monkeypatch.setattr(client, "stream", broken)

    feed = al.StateFeed(client, CONV)

    assert feed.wait(2.0) == [("failed", "unreadable")]


def test_watch_waits_before_reopening_a_stream_that_ended(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "hosting_state", lambda repo: HOSTED)
    env.fake.streams["StreamAgentStateUpdates"] = lambda body: iter(
        [update("IDLE"), ("end", {})]
    )
    w = following(env, capsys)
    heard: list[tuple[str, str]] = []
    for _ in range(4):
        if ("ended", "") in heard:
            break
        heard += w.watch.wait(0.5)

    w.watch.tick(START + 5, heard)
    w.watch.tick(START + 10)
    w.watch.tick(START + 15)
    soon = stream_requests(env)
    w.watch.tick(START + 40)
    w.watch.wait(0.5)

    assert ("ended", "") in heard
    assert w.lines() == []
    assert (soon, stream_requests(env)) == (1, 2)


def test_watch_checks_the_lock_again_after_the_clock_was_set_back(
    env: Env, watching: Callable[..., Watching], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(al, "TRANSPORT_EVERY_SECONDS", 60.0)
    asked: list[Path] = []
    monkeypatch.setattr(
        al, "lock_holders", lambda path: asked.append(path) or [os.getpid()]
    )
    w = watching()

    w.ticks(5)
    same_verdict = len(asked)
    w.ticks(-3600)

    assert (same_verdict, len(asked)) == (1, 2)


# --- rows that open with a slash -------------------------------------------------------------


@pytest.mark.parametrize(
    "row",
    [
        "/boost Lead (advisor). ruling: something meant for another conversation",
        "/tmp/notes.md is where the other conversation keeps its plan",
    ],
)
def test_foreign_lead_message_or_path_is_not_taken_for_a_command(row: str) -> None:
    screen = "\n".join([f"> {row}", "  Working on it.", RULE * 2, ">", RULE * 2])

    assert al.match_screen(screen, STEPS) == "mismatch"


def test_command_agy_handled_itself_still_decides_nothing() -> None:
    lines = SCREEN.splitlines()
    lines.insert(5, "> /model")

    assert al.match_screen("\n".join(lines), STEPS) == "match"


# --- a draft that wraps, and a pane that changes while the lock is looked up -----------------


def test_draft_that_wraps_over_several_rows_is_still_the_input_box() -> None:
    wrapped = FakeTmux().render(
        {"history": [user_row("earlier")], "draft": LINE, "wrap": 20}
    )

    assert len([row for row in wrapped.splitlines() if row.startswith("  ")]) >= 2
    assert al.input_box(wrapped) == "text"
    assert al.box_holds(wrapped, LINE)
    assert not al.box_holds(wrapped, LINE.replace("lock", "unlock"))


def test_options_between_two_rules_are_never_an_empty_box() -> None:
    dialog = "\n".join(
        [RULE * 2, "\x1b[94m> 1. Yes\x1b[39m", "  2. No", RULE * 2, "? for shortcuts"]
    )

    assert al.input_box(dialog) == "text"
    assert not al.box_holds(dialog, LINE)


def test_line_that_wraps_in_the_box_is_typed_entered_and_confirmed(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    env.live_pane()["wrap"] = 24
    no_rpc(monkeypatch)

    code, out, _ = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == 0
    assert out.splitlines()[-1] == "typed"
    assert env.tmux.typed() == [LINE]
    assert env.tmux.enters() == 1


@pytest.mark.parametrize(
    ("change", "expected"),
    [("draft", "input line is not empty"), ("gone", "pane changed during the checks")],
)
def test_pane_is_looked_at_again_after_the_lock_check(
    env: Env,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    change: str,
    expected: str,
) -> None:
    env.bind()
    pane = env.live_pane()
    env.write_daemon(version="9.9.9")

    def slow_lookup(path: Path) -> list[int]:
        if change == "draft":
            pane["draft"] = "the owner started to type"
        else:
            env.tmux.panes.clear()
        return [os.getpid()]

    monkeypatch.setattr(al, "lock_holders", slow_lookup)

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_NOT_SENT
    assert expected in err
    assert env.tmux.verbs().count("send-keys") == 0


def test_send_record_with_a_broken_byte_still_guards_typed_text(
    env: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env.bind()
    pane = env.live_pane()
    pane["ignore_enter"] = 99
    no_rpc(monkeypatch)
    run(capsys, *send_args(env), "--pane", "lead:0")
    record = env.state / "sends.jsonl"
    record.write_bytes(b"\xff\xfe not utf-8\n" + record.read_bytes())
    pane.update({"ignore_enter": 0, "draft": ""})

    code, _, err = run(capsys, *send_args(env), "--pane", "lead:0")

    assert code == al.EXIT_NOT_SENT
    assert "typed and is not confirmed" in err
    assert env.tmux.typed() == [LINE]


def test_reply_line_of_many_brackets_does_not_stall_the_match() -> None:
    steps = [user_step("Owner asks for the feature."), agent_step("[" * 80_000)]
    screen = screen_of("> Owner asks for the feature.")
    started = time.monotonic()

    verdict = al.match_screen(screen, steps, strict=True)

    assert verdict == "undecidable"
    assert time.monotonic() - started < 5.0
