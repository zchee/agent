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

import json
import os
import stat
import struct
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


STEPS = [
    user_step("Owner asks for the feature."),
    agent_step("Working on it."),
    user_step("Lead (advisor). advice: check the lock order.", "agy-lead-abc"),
    command_step("go test ./...", 1),
]


@dataclass
class Env:
    """Everything a test needs to drive the helper against the fake server."""

    fake: FakeAgy
    home: Path
    state: Path
    ledger: Path
    daemon_file: Path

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


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    """A fake agy home, a state directory and a running fake server."""
    home = tmp_path / "agy-home"
    (home / "daemon").mkdir(parents=True)
    (home / "presence").mkdir()
    for conversation in (CONV, OTHER):
        (home / "presence" / f"{conversation}.lock").touch()
    ledger = tmp_path / "ledger.md"
    ledger.write_text("one\n", encoding="utf-8")
    fake = FakeAgy()
    fake.start()
    fake.unary["GetAllCascadeTrajectories"] = lambda body: {
        "trajectorySummaries": {CONV: summary(), OTHER: summary()}
    }
    fake.unary["GetCascadeTrajectorySteps"] = lambda body: {
        "steps": STEPS[int(body.get("stepOffset", 0)) :]
    }
    monkeypatch.setenv("AGY_LEAD_AGY_HOME", str(home))
    monkeypatch.setenv("AGY_LEAD_HOME", str(tmp_path / "state"))
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(al, "lock_holders", lambda path: [os.getpid()])
    monkeypatch.setattr(al, "listener_pids", lambda port: [os.getpid()])
    result = Env(
        fake, home, tmp_path / "state", ledger, home / "daemon" / "cli-server.json"
    )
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
        (al.CONVERSATIONS, "DeleteConversation"),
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


def test_no_command_takes_a_method_name() -> None:
    parser = al.build_parser()
    options = {
        option
        for action in parser._subparsers._group_actions
        for sub in action.choices.values()
        for a in sub._actions
        for option in a.option_strings
    }

    assert not {o for o in options if "method" in o or "rpc" in o or "service" in o}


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
        "[1] agent: Working on it.",
        "[2] user (lead): Lead (advisor). advice: check the lock order.",
        "[3] command (exit 1): go test ./...",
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
    assert last.splitlines() == ["[3] command (exit 1): go test ./..."]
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

    monkeypatch.setattr(al, "conversation_summary", boom)

    code, out, err = run(capsys, "status", "--ledger", str(env.ledger))

    assert code != 0
    assert TOKEN not in out + err
