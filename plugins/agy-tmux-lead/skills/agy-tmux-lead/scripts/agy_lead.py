#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Lead agy (the Antigravity CLI) from another agent: read its conversation state.

agy's TUI attaches to a shared local server. This helper talks Connect JSON to that
server on 127.0.0.1 with the token from the server's daemon file, and only for a
conversation that was bound to a ledger beforehand. The RPC is private to agy and
changes without notice, so every use is gated: the daemon file must be private to
this user, the server must be the process that listens on its port, the agy build
must be one this helper was confirmed against, and the server must be the only
holder of the conversation's presence lock. A TUI started with --no-server holds
that lock itself; a call for such a conversation would make the shared server load
a second copy of it.

The token is read in this process and is never written to an argument, an
environment variable, a file or the output. Only the calls in ALLOWED can be made.

Standard library only, so it runs under any python3 (3.9+).
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import http.client
import json
import logging
import os
import re
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path

logger = logging.getLogger("agy_lead")

LOOPBACK = "127.0.0.1"
LANGUAGE_SERVER = "exa.language_server_pb.LanguageServerService"
CONVERSATIONS = "product.v1.ConversationService"
TOKEN_HEADER = "x-antigravity-csrf-token"
ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        (LANGUAGE_SERVER, "GetAllCascadeTrajectories"),
        (LANGUAGE_SERVER, "GetCascadeTrajectorySteps"),
        (LANGUAGE_SERVER, "GetSlashCommands"),
        (LANGUAGE_SERVER, "StreamAgentStateUpdates"),
        (LANGUAGE_SERVER, "SendUserCascadeMessage"),
    }
)
# agy builds whose RPC shapes and lock behaviour were checked against a real TUI.
BUILTIN_CONFIRMED_BUILDS: frozenset[tuple[str, str]] = frozenset(
    {("1.6.7", "7ee7bf391f463b66")}
)
CONNECT_CODES = frozenset(
    {
        "canceled",
        "unknown",
        "invalid_argument",
        "deadline_exceeded",
        "not_found",
        "already_exists",
        "permission_denied",
        "resource_exhausted",
        "failed_precondition",
        "aborted",
        "out_of_range",
        "unimplemented",
        "internal",
        "unavailable",
        "data_loss",
        "unauthenticated",
    }
)
END_STREAM_FLAG = 0x02
MAX_BODY_BYTES = 64 * 1024 * 1024
MAX_FRAME_BYTES = 64 * 1024 * 1024
LSOF_TIMEOUT_S = 5.0
LEAD_MESSAGE_ID_PREFIX = "agy-lead-"

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_NOT_SENT = 3
EXIT_UNCERTAIN = 4
EXIT_BINDING = 5

UUID_RE = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z")
TOKEN_RE = re.compile(r"[\x21-\x7e]{1,512}\Z")
BUILD_FIELD_RE = re.compile(r"[\w.+-]{1,64}\Z")
IDENTIFIER_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")
LEAD_TEXT_RE = re.compile(r"(?:/[\w-]+\s+)?Lead \(advisor\)\.\s")


class LeadError(Exception):
    """A failure reported to the caller in one line.

    The message is built from fixed text and validated values only, so it can be
    printed without a risk of carrying the token or conversation text.
    """

    def __init__(self, message: str, exit_code: int = EXIT_NOT_SENT) -> None:
        super().__init__(message)
        self.exit_code = exit_code


class RpcError(LeadError):
    """A call to the shared server failed.

    Attributes:
        code: The Connect error code when the server sent a known one, else "".
        sent: False only when the connection was refused before a byte was written,
            which is the one transport failure that proves the server saw nothing.
    """

    def __init__(self, method: str, detail: str, code: str = "", sent: bool = True):
        super().__init__(f"{method} failed: {code or detail}")
        self.code = code
        self.sent = sent


class StreamSilent(LeadError):
    """A stream delivered nothing within the read timeout."""


class Redactor:
    """Replaces known secret values in text that is about to be printed."""

    def __init__(self) -> None:
        self._secrets: set[str] = set()

    def add(self, secret: str) -> None:
        """Remember a value that must never be printed."""
        if secret:
            self._secrets.add(secret)

    def clean(self, text: str) -> str:
        """Return `text` with every remembered value replaced."""
        for secret in self._secrets:
            text = text.replace(secret, "[redacted]")
        return text


REDACT = Redactor()


class _RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return REDACT.clean(super().format(record))


def emit(text: str) -> None:
    """Write one line to stdout with secrets removed."""
    sys.stdout.write(REDACT.clean(text) + "\n")
    sys.stdout.flush()


def as_dict(value: object) -> dict[str, object]:
    """Return `value` when it is a JSON object, else an empty one."""
    return value if isinstance(value, dict) else {}


def as_list(value: object) -> list[object]:
    """Return `value` when it is a JSON array, else an empty one."""
    return value if isinstance(value, list) else []


def as_str(value: object) -> str:
    """Return `value` when it is a string, else an empty one."""
    return value if isinstance(value, str) else ""


def agy_home() -> Path:
    """Directory in which agy keeps its daemon file and presence locks."""
    override = os.environ.get("AGY_LEAD_AGY_HOME")
    return Path(override) if override else Path.home() / ".gemini" / "antigravity-cli"


def state_home() -> Path:
    """Directory in which this helper keeps bindings and its own records."""
    override = os.environ.get("AGY_LEAD_HOME")
    if override:
        return Path(override)
    base = os.environ.get("XDG_STATE_HOME")
    root = Path(base) if base else Path.home() / ".local" / "state"
    return root / "agy-lead"


def write_private(path: Path, text: str) -> None:
    """Replace `path` with `text` atomically, readable by this user only."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise


@dataclass(frozen=True)
class Daemon:
    """What the shared server's daemon file says about the running server."""

    pid: int
    port: int
    version: str
    binary_id: str
    token: str = field(repr=False)


def _valid_int(value: object, low: int, high: int) -> bool:
    return (
        isinstance(value, int) and not isinstance(value, bool) and low <= value <= high
    )


def load_daemon() -> Daemon:
    """Read the shared server's daemon file.

    The file is opened without following a final symlink and every check is made
    on the opened descriptor, so the checked file is the file that is read.

    Returns:
        The server's pid, port, build and token.

    Raises:
        LeadError: The file is missing, is not a private regular file of this
            user, or does not have the expected fields.
    """
    path = agy_home() / "daemon" / "cli-server.json"
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        raise LeadError("no shared agy server (its daemon file is missing)") from None
    except OSError as error:
        if error.errno in (errno.ELOOP, errno.EMLINK):
            raise LeadError("the daemon file is not a regular file") from None
        raise LeadError("the daemon file cannot be opened") from None
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise LeadError("the daemon file is not a regular file")
        if info.st_uid != os.geteuid():
            raise LeadError("the daemon file is not owned by this user")
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise LeadError("the daemon file is readable by other users")
        raw = stream.read(MAX_BODY_BYTES)
    try:
        data = as_dict(json.loads(raw))
    except ValueError:
        data = {}
    token = as_str(data.get("csrfToken"))
    REDACT.add(token)
    pid, port = data.get("pid"), data.get("port")
    version, binary_id = as_str(data.get("version")), as_str(data.get("binaryId"))
    valid = (
        _valid_int(pid, 1, 2**31 - 1)
        and _valid_int(port, 1, 65535)
        and TOKEN_RE.match(token)
        and BUILD_FIELD_RE.match(version)
        and BUILD_FIELD_RE.match(binary_id)
    )
    if not valid or not isinstance(pid, int) or not isinstance(port, int):
        raise LeadError("the daemon file has unexpected content")
    return Daemon(pid, port, version, binary_id, token)


def pid_alive(pid: int) -> bool:
    """Whether a process with this pid exists."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _lsof_pids(arguments: list[str]) -> list[int] | None:
    """Run lsof with `-F p` style output and return the pids it names.

    Returns:
        The sorted pids, an empty list when lsof found no process, or None when
        lsof is missing, timed out or printed something unexpected.
    """
    tool = shutil.which("lsof")
    if tool is None:
        return None
    try:
        done = subprocess.run(
            [tool, *arguments],
            capture_output=True,
            text=True,
            timeout=LSOF_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    pids: set[int] = set()
    for line in done.stdout.splitlines():
        if not line.startswith("p"):
            continue
        if not line[1:].isdigit():
            return None
        pids.add(int(line[1:]))
    if not pids and done.returncode not in (0, 1):
        return None
    return sorted(pids)


def lock_holders(path: Path) -> list[int] | None:
    """Pids of the processes that have `path` open, or None when unknown."""
    return _lsof_pids(["-F", "p", "--", str(path)])


def listener_pids(port: int) -> list[int] | None:
    """Pids of the processes listening on the loopback TCP port, or None."""
    return _lsof_pids(["-nP", f"-iTCP@{LOOPBACK}:{port}", "-sTCP:LISTEN", "-F", "p"])


def confirmed_builds() -> frozenset[tuple[str, str]]:
    """Builds RPC may be used with: the built-in ones and those recorded locally."""
    builds = set(BUILTIN_CONFIRMED_BUILDS)
    try:
        text = (state_home() / "confirmed-builds.json").read_text(encoding="utf-8")
        entries = as_list(json.loads(text))
    except (OSError, ValueError):
        entries = []
    for entry in entries:
        version = as_str(as_dict(entry).get("version"))
        binary_id = as_str(as_dict(entry).get("binaryId"))
        if BUILD_FIELD_RE.match(version) and BUILD_FIELD_RE.match(binary_id):
            builds.add((version, binary_id))
    return frozenset(builds)


@dataclass(frozen=True)
class Transport:
    """Whether RPC may be used for one conversation, and why not."""

    reason: str
    daemon: Daemon | None = None


def _lock_reason(daemon: Daemon, conversation: str) -> str:
    lock = agy_home() / "presence" / f"{conversation}.lock"
    if not lock.is_file():
        return "the conversation has no presence lock"
    holders = lock_holders(lock)
    if holders is None:
        return "the holder of the conversation's lock could not be read (lsof)"
    if not holders:
        return "no process holds the conversation's lock"
    if len(holders) > 1:
        return "more than one process holds the conversation's lock"
    if holders != [daemon.pid]:
        return "a standalone agy holds this conversation, not the shared server"
    return ""


def check_transport(conversation: str) -> Transport:
    """Decide whether RPC may be used for `conversation`, without calling it.

    Args:
        conversation: The conversation id.

    Returns:
        A Transport whose `reason` is empty when every check passed.

    Raises:
        LeadError: `conversation` is not a conversation id.
    """
    if not UUID_RE.match(conversation):
        raise LeadError("that is not a conversation id", EXIT_BINDING)
    try:
        daemon = load_daemon()
    except LeadError as error:
        return Transport(str(error))
    if not pid_alive(daemon.pid):
        return Transport("the shared agy server is not running", daemon)
    listeners = listener_pids(daemon.port)
    if listeners is None:
        return Transport(
            "the listener of the server's port could not be read (lsof)", daemon
        )
    if daemon.pid not in listeners:
        return Transport("another process listens on the server's port", daemon)
    if (daemon.version, daemon.binary_id) not in confirmed_builds():
        return Transport(
            f"agy {daemon.version} (build {daemon.binary_id}) is not confirmed for RPC",
            daemon,
        )
    return Transport(_lock_reason(daemon, conversation), daemon)


def read_exact(read: Callable[[int], bytes], size: int) -> bytes:
    """Read `size` bytes, or fewer only when the stream ended."""
    parts: list[bytes] = []
    remaining = size
    while remaining > 0:
        part = read(remaining)
        if not part:
            break
        parts.append(part)
        remaining -= len(part)
    return b"".join(parts)


def read_frames(read: Callable[[int], bytes]) -> Iterator[tuple[int, bytes]]:
    """Split a Connect stream into (flags, payload) envelopes.

    Raises:
        RpcError: An envelope is truncated or larger than MAX_FRAME_BYTES.
    """
    while True:
        head = read_exact(read, 5)
        if not head:
            return
        if len(head) < 5:
            raise RpcError("stream", "truncated frame")
        flags, size = struct.unpack(">BI", head)
        if size > MAX_FRAME_BYTES:
            raise RpcError("stream", "oversized frame")
        payload = read_exact(read, size)
        if len(payload) < size:
            raise RpcError("stream", "truncated frame")
        yield flags, payload


def _connect_code(raw: bytes) -> str:
    try:
        body = as_dict(json.loads(raw))
    except ValueError:
        return ""
    code = as_str(as_dict(body.get("error")).get("code")) or as_str(body.get("code"))
    return code if code in CONNECT_CODES else ""


class Client:
    """Connect JSON client for the shared server, limited to the calls in ALLOWED."""

    def __init__(self, daemon: Daemon) -> None:
        self._daemon = daemon

    def _open(
        self, service: str, method: str, timeout: float
    ) -> http.client.HTTPConnection:
        if (service, method) not in ALLOWED:
            raise LeadError(f"{method} is not an allowed call")
        return http.client.HTTPConnection(LOOPBACK, self._daemon.port, timeout=timeout)

    def _headers(self, content_type: str) -> dict[str, str]:
        return {
            "Content-Type": content_type,
            "Connect-Protocol-Version": "1",
            TOKEN_HEADER: self._daemon.token,
        }

    def call(
        self, service: str, method: str, body: dict[str, object], timeout: float = 10.0
    ) -> dict[str, object]:
        """Make one unary call.

        Returns:
            The response object.

        Raises:
            LeadError: The call is not in ALLOWED; nothing was sent.
            RpcError: The call failed. `sent` is False only when the connection was
                refused, and `code` holds a known Connect code when one came back.
        """
        connection = self._open(service, method, timeout)
        try:
            try:
                connection.connect()
            except OSError:
                raise RpcError(method, "connection refused", sent=False) from None
            try:
                connection.request(
                    "POST",
                    f"/{service}/{method}",
                    body=json.dumps(body).encode(),
                    headers=self._headers("application/json"),
                )
                response = connection.getresponse()
                raw = response.read(MAX_BODY_BYTES)
            except (OSError, http.client.HTTPException):
                raise RpcError(method, "no response") from None
        finally:
            connection.close()
        if response.status != 200:
            raise RpcError(method, f"http {response.status}", _connect_code(raw))
        try:
            parsed = json.loads(raw)
        except ValueError:
            raise RpcError(method, "invalid response") from None
        if not isinstance(parsed, dict):
            raise RpcError(method, "invalid response")
        return parsed

    def stream(
        self,
        service: str,
        method: str,
        body: dict[str, object],
        read_timeout: float = 30.0,
    ) -> Iterator[dict[str, object]]:
        """Open a server stream and yield its messages until it ends.

        Raises:
            LeadError: The call is not in ALLOWED; nothing was sent.
            StreamSilent: Nothing arrived for `read_timeout` seconds.
            RpcError: The stream failed or ended with an error.
        """
        connection = self._open(service, method, read_timeout)
        return self._messages(connection, service, method, body)

    def _messages(
        self,
        connection: http.client.HTTPConnection,
        service: str,
        method: str,
        body: dict[str, object],
    ) -> Iterator[dict[str, object]]:
        payload = json.dumps(body).encode()
        try:
            try:
                connection.connect()
            except OSError:
                raise RpcError(method, "connection refused", sent=False) from None
            try:
                connection.request(
                    "POST",
                    f"/{service}/{method}",
                    body=struct.pack(">BI", 0, len(payload)) + payload,
                    headers=self._headers("application/connect+json"),
                )
                response = connection.getresponse()
                if response.status != 200:
                    raw = response.read(MAX_BODY_BYTES)
                    raise RpcError(
                        method, f"http {response.status}", _connect_code(raw)
                    )
                for flags, raw in read_frames(response.read):
                    if flags & END_STREAM_FLAG:
                        code = _connect_code(raw)
                        if code or b'"error"' in raw:
                            raise RpcError(method, "stream error", code)
                        return
                    with contextlib.suppress(ValueError):
                        message = json.loads(raw)
                        if isinstance(message, dict):
                            yield message
            # Not an alias of TimeoutError before Python 3.10.
            except socket.timeout:  # noqa: UP041
                raise StreamSilent(f"{method} was silent") from None
            except (OSError, http.client.HTTPException):
                raise RpcError(method, "connection lost") from None
        finally:
            connection.close()


@dataclass
class Binding:
    """The conversation a ledger's agy run was bound to."""

    ledger: str
    conversation: str
    pane: str
    workspace: str
    bound_at: str


def _binding_path(ledger: str) -> Path:
    key = hashlib.sha256(ledger.encode()).hexdigest()[:24]
    return state_home() / "bindings" / f"{key}.json"


def save_binding(binding: Binding) -> None:
    """Write the binding state file of the binding's ledger."""
    binding.ledger = str(Path(binding.ledger).resolve())
    write_private(_binding_path(binding.ledger), json.dumps(asdict(binding), indent=1))


def load_binding(ledger: Path) -> Binding:
    """Read the binding of one ledger. No other binding is ever used as a default.

    Raises:
        LeadError: The ledger has no valid binding (exit code EXIT_BINDING).
    """
    resolved = str(ledger.resolve())
    try:
        data = as_dict(json.loads(_binding_path(resolved).read_text(encoding="utf-8")))
    except FileNotFoundError:
        raise LeadError(
            "this ledger is not bound to a conversation; run bind first", EXIT_BINDING
        ) from None
    except (OSError, ValueError):
        data = {}
    binding = Binding(
        ledger=as_str(data.get("ledger")),
        conversation=as_str(data.get("conversation")),
        pane=as_str(data.get("pane")),
        workspace=as_str(data.get("workspace")),
        bound_at=as_str(data.get("bound_at")),
    )
    if binding.ledger != resolved or not UUID_RE.match(binding.conversation):
        raise LeadError(
            "this ledger's binding is not valid; run bind again", EXIT_BINDING
        )
    return binding


def conversation_summary(client: Client, conversation: str) -> dict[str, object] | None:
    """The server's summary of one conversation, or None when it does not list it."""
    listing = client.call(
        LANGUAGE_SERVER, "GetAllCascadeTrajectories", {"excludeSubtrajectories": True}
    )
    summaries = as_dict(listing.get("trajectorySummaries"))
    return as_dict(summaries[conversation]) if conversation in summaries else None


@dataclass
class Session:
    """A bound conversation and, when RPC is usable, a client and its summary."""

    binding: Binding
    reason: str
    daemon: Daemon | None = None
    client: Client | None = None
    summary: dict[str, object] = field(default_factory=dict)


def open_session(binding: Binding) -> Session:
    """Run the checks for the bound conversation and read its summary.

    The lock check runs before the first call, so a conversation the shared server
    does not hold is never touched.
    """
    transport = check_transport(binding.conversation)
    if transport.reason or transport.daemon is None:
        return Session(binding, transport.reason, transport.daemon)
    client = Client(transport.daemon)
    try:
        summary = conversation_summary(client, binding.conversation)
    except RpcError as error:
        return Session(binding, str(error), transport.daemon)
    if summary is None:
        reason = "the shared server does not list this conversation"
        return Session(binding, reason, transport.daemon)
    return Session(binding, "", transport.daemon, client, summary)


def run_state(summary: dict[str, object]) -> str:
    """The conversation's run state in plain words.

    agy reports IDLE while a command it put in the background still runs, with
    `notFullyIdle` set; that is not idle for the purpose of sending.
    """
    status = as_str(summary.get("status"))
    if status == "CASCADE_RUN_STATUS_IDLE":
        return "running (background work)" if summary.get("notFullyIdle") else "idle"
    known = {
        "CASCADE_RUN_STATUS_RUNNING": "running",
        "CASCADE_RUN_STATUS_CANCELING": "canceling",
    }
    return known.get(status, "unknown")


def waiting_kinds(summary: dict[str, object]) -> list[str]:
    """Kinds of the steps that wait for an answer; never their content."""
    kinds: list[str] = []
    for entry in as_list(summary.get("waitingSteps")):
        requested = as_dict(
            as_dict(as_dict(entry).get("step")).get("requestedInteraction")
        )
        names = [name for name in requested if IDENTIFIER_RE.match(name)]
        kinds.extend(names or ["unknown"])
    return kinds


def clip(text: str, width: int) -> str:
    """Collapse whitespace to single spaces and cut the result to `width`."""
    flat = " ".join(text.split())
    return flat if len(flat) <= width else flat[:width] + "..."


def _suffix(value: object, prefix: str) -> str:
    text = as_str(value)
    name = text[len(prefix) :] if text.startswith(prefix) else ""
    return name.lower() if IDENTIFIER_RE.match(name) else "unknown"


def is_lead_message(user_input: dict[str, object]) -> bool:
    """Whether a user-input step was sent by the lead rather than typed by the owner.

    A message sent by this helper carries its message id prefix; one the lead typed
    into the pane is recognised by the sender label that opens it.
    """
    if as_str(user_input.get("clientMessageId")).startswith(LEAD_MESSAGE_ID_PREFIX):
        return True
    return bool(LEAD_TEXT_RE.match(as_str(user_input.get("userResponse"))))


def describe_step(index: int, step: dict[str, object], width: int) -> str:
    """One line for one step: who or what, and its text cut to `width`."""
    status = _suffix(step.get("status"), "CORTEX_STEP_STATUS_")
    if "userInput" in step:
        user_input = as_dict(step["userInput"])
        who = "lead" if is_lead_message(user_input) else "owner"
        return f"[{index}] user ({who}): {clip(as_str(user_input.get('userResponse')), width)}"
    if "plannerResponse" in step:
        text = as_str(as_dict(step["plannerResponse"]).get("response"))
        return (
            f"[{index}] agent: {clip(text, width)}"
            if text
            else f"[{index}] agent ({status})"
        )
    if "runCommand" in step:
        command = as_dict(step["runCommand"])
        code = command.get("exitCode")
        state = f"exit {code}" if _valid_int(code, -255, 255) else status
        return f"[{index}] command ({state}): {clip(as_str(command.get('commandLine')), width)}"
    return f"[{index}] {_suffix(step.get('type'), 'CORTEX_STEP_TYPE_')} ({status})"


def read_steps(session: Session, offset: int) -> list[dict[str, object]]:
    """Steps of the bound conversation from `offset` on.

    Raises:
        LeadError: RPC is not usable for this conversation.
        RpcError: The call failed.
    """
    if session.client is None:
        raise LeadError(session.reason)
    reply = session.client.call(
        LANGUAGE_SERVER,
        "GetCascadeTrajectorySteps",
        {"cascadeId": session.binding.conversation, "stepOffset": offset},
    )
    return [as_dict(step) for step in as_list(reply.get("steps"))]


def cmd_status(args: argparse.Namespace) -> int:
    """Print the transport and the bound conversation's state as facts."""
    session = open_session(load_binding(Path(args.ledger)))
    binding = session.binding
    if session.client is None:
        emit(f"transport: send-keys ({session.reason})")
        emit(f"conversation: {binding.conversation[:8]} (pane {binding.pane})")
        return EXIT_OK
    daemon = session.daemon
    build = f"agy {daemon.version}, build {daemon.binary_id}" if daemon else "agy"
    steps = session.summary.get("stepCount")
    emit(f"transport: rpc ({build})")
    emit(f"conversation: {binding.conversation[:8]} (pane {binding.pane})")
    emit(f"state: {run_state(session.summary)}")
    emit(f"steps: {steps if _valid_int(steps, 0, 2**31) else 'unknown'}")
    emit(f"waiting: {', '.join(waiting_kinds(session.summary)) or 'none'}")
    return EXIT_OK


def cmd_tail(args: argparse.Namespace) -> int:
    """Print the last steps of the bound conversation, one line per step."""
    session = open_session(load_binding(Path(args.ledger)))
    if session.client is None:
        raise LeadError(
            f"cannot read the conversation over RPC ({session.reason}); read the pane instead"
        )
    count = session.summary.get("stepCount")
    total = count if isinstance(count, int) and _valid_int(count, 0, 2**31) else 0
    offset = args.since if args.since is not None else max(0, total - args.max)
    for index, step in enumerate(read_steps(session, offset)[: args.max], start=offset):
        emit(describe_step(index, step, args.width))
    return EXIT_OK


def _count(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must not be negative")
    return value


def build_parser() -> argparse.ArgumentParser:
    """The command line: one subcommand per action, each bound to a ledger."""
    parser = argparse.ArgumentParser(
        prog="agy_lead.py",
        description="Read and steer an agy conversation that was bound to a ledger.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    ledger_help = "the ledger file of the agy run; selects the bound conversation"

    status = commands.add_parser("status", help="transport and run state, as facts")
    status.add_argument("--ledger", required=True, help=ledger_help)
    status.set_defaults(run=cmd_status)

    tail = commands.add_parser("tail", help="the last steps of the conversation")
    tail.add_argument("--ledger", required=True, help=ledger_help)
    tail.add_argument("--since", type=_count, help="first step index to print")
    tail.add_argument("--max", type=_count, default=20, help="number of steps (20)")
    tail.add_argument(
        "--width", type=_count, default=400, help="characters per step (400)"
    )
    tail.set_defaults(run=cmd_tail)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one command and return its exit code."""
    args = build_parser().parse_args(argv)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_RedactingFormatter("agy-lead: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        return int(args.run(args))
    except LeadError as error:
        logger.error("%s", error)
        return error.exit_code
    except Exception as error:  # noqa: BLE001
        # A traceback could show a local that holds the token, so only the type
        # of an unexpected failure is reported.
        logger.error("internal error (%s)", type(error).__name__)
        return EXIT_FAILED
    finally:
        logger.removeHandler(handler)


if __name__ == "__main__":
    sys.exit(main())
