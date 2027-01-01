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
import base64
import binascii
import contextlib
import errno
import fcntl
import hashlib
import http.client
import json
import logging
import os
import queue
import re
import shlex
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import uuid
from collections.abc import Callable, Generator, Iterator
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

logger = logging.getLogger("agy_lead")

LOOPBACK = "127.0.0.1"
LANGUAGE_SERVER = "exa.language_server_pb.LanguageServerService"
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
# lsof looks at every process to find who has a file open; seconds on a busy machine.
LSOF_TIMEOUT_S = 20.0
LEAD_MESSAGE_ID_PREFIX = "agy-lead-"
SENDER_LABEL = "Lead (advisor)."
NO_LOCK_HOLDER = "no process holds the conversation's lock"
KIND_LABELS = {"ruling": "ruling", "advice": "advice, not a ruling"}
SLASH_COMMANDS = ("boost", "swarm", "teamwork")
DELIVERY = {
    "idle": "MESSAGE_DELIVERY_STRATEGY_WHEN_IDLE",
    "next": "MESSAGE_DELIVERY_STRATEGY_NEXT_INVOCATION",
}
# The only failures after which the server certainly did not take the message.
UNDELIVERED_CODES = frozenset(
    {
        "unauthenticated",
        "permission_denied",
        "not_found",
        "invalid_argument",
        "unimplemented",
    }
)
MAX_MESSAGE_CHARS = 32 * 1024
SEND_TIMEOUT_SECONDS = 15.0
CONFIRM_SECONDS = 6.0
CONFIRM_POLL_SECONDS = 0.5
SNAPSHOT_TIMEOUT_SECONDS = 3.0
UNCONFIRMED_HOLD_SECONDS = 600.0
TMUX_TIMEOUT_S = 10.0
MAX_PROCESS_DEPTH = 16
TYPE_SETTLE_SECONDS = 1.0
WATCH_TICK_SECONDS = 5.0
WATCH_MIN_TICK_SECONDS = 1.0
# An idle conversation's stream is silent for as long as it is idle, so the
# stream is reopened after this long without a frame instead of being trusted.
STREAM_SILENCE_SECONDS = 60.0
STREAM_RETRY_SECONDS = 30.0
# A watch only reads, so it repeats the slow lock check this often; a send
# always checks.
TRANSPORT_EVERY_SECONDS = 60.0
# A run state is reported once it lasted this long, so a turn that flips between
# running and idle every few seconds produces one line and not a stream of them.
STATE_HOLD_SECONDS = 8.0
QUIET_AFTER_SECONDS = 90.0
HOSTING_EVERY_SECONDS = 30.0
BINDING_EVERY_SECONDS = 30.0
HOSTING_TIMEOUT_S = 20.0
MAX_CATCHUP_LINES = 12
SELFTEST_MODEL = "gemini-helium-low"
SELFTEST_WAIT_SECONDS = 120.0
SELFTEST_POLL_SECONDS = 1.0
SELFTEST_SETTLE_SECONDS = 2.0
TRUST_PROMPT = "Do you trust the contents of this project?"
FIRST_PROMPT = "Reply with the single word READY."
LEDGER_LINE_CHARS = 320
KEYS_CONFIRM_SECONDS = 8.0
KEYS_POLL_SECONDS = 0.5
# Steps read to compare a conversation with a pane, and how many of the newest
# text-bearing ones may identify it by agent text.
MATCH_WINDOW_STEPS = 200
FRAGMENT_STEPS = 3
MIN_FRAGMENT_CHARS = 16
MIN_AGENT_FRAGMENT_CHARS = 24
RECENT_SEND_RECORDS = 200
MAX_FRAGMENT_CHARS = 80
MAX_REPLY_LINE_CHARS = 4096
MAX_BOX_ROWS = 24
USER_MARK = "> "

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
SLASH_PREFIX_RE = re.compile(r"/[\w-]+\s+")
COMMAND_ROW_RE = re.compile(r"/[\w-]+(?:\s|\Z)")
MARKDOWN_LINK_RE = re.compile(r"\[([^\]\n]*)\]\([^)\n]*\)")
ANSI_RE = re.compile(r"\x1b\[[0-9;:?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
SGR_RE = re.compile(r"(\x1b\[[0-9;]*m)")
RULE_PREFIX = "\u2500" * 10
PANE_RE = re.compile(r"[\w.:%@$+=][\w.:%@$+-]{0,127}\Z")
PANE_ID_RE = re.compile(r"%\d{1,9}\Z")
LABEL_RE = re.compile(
    r"Lead \(advisor\)\.\s*(?:ruling|advice, not a ruling|advice)\s*:\s*"
)
SOCKET_RE = re.compile(r"[\w.+][\w.+-]{0,63}\Z")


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

    @property
    def undelivered(self) -> bool:
        """Whether the failure proves that the server did not act on the request."""
        return not self.sent or self.code in UNDELIVERED_CODES


class NotSent(LeadError):
    """Nothing reached agy over RPC, so another way of sending is still safe."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"not sent: {reason}", EXIT_NOT_SENT)
        self.reason = reason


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


def utc_now() -> str:
    """The current time in UTC, to the second, as ISO 8601."""
    # datetime.UTC needs Python 3.11.
    return datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: UP017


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


def parent_pid(pid: int) -> int:
    """The parent of a process, or 0 when it cannot be read."""
    tool = shutil.which("ps")
    if tool is None:
        return 0
    try:
        done = subprocess.run(
            [tool, "-o", "ppid=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=TMUX_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    text = done.stdout.strip()
    return int(text) if text.isdigit() else 0


def runs_under(pid: int, ancestor: int) -> bool:
    """Whether `pid` is `ancestor` or one of its descendants."""
    for _ in range(MAX_PROCESS_DEPTH):
        if pid == ancestor:
            return True
        if pid <= 1:
            return False
        pid = parent_pid(pid)
    return False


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
        return NO_LOCK_HOLDER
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
    if listeners != [daemon.pid]:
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
    ) -> Generator[dict[str, object], None, None]:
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
    ) -> Generator[dict[str, object], None, None]:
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
                    try:
                        message = json.loads(raw)
                    except ValueError:
                        message = None
                    # A frame that is not an object still counts as one message,
                    # so a caller with a deadline gets to look at the clock.
                    yield message if isinstance(message, dict) else {}
            # Not an alias of TimeoutError before Python 3.10.
            except socket.timeout:  # noqa: UP041
                raise StreamSilent(f"{method} was silent") from None
            except (OSError, http.client.HTTPException):
                raise RpcError(method, "connection lost") from None
        finally:
            connection.close()


@dataclass
class PendingSend:
    """A message the server accepted that is not yet a step of the conversation."""

    id: str
    sha256: str
    sent_at: float
    steps_before: int
    state: str


@dataclass
class Binding:
    """The conversation a ledger's agy run was bound to.

    `pane_id` and `pane_pid` are what tmux reported when the binding was made.
    The id addresses the pane exactly (a name can match another session by
    prefix), and the pid tells a restarted agy from the one that was bound.
    """

    ledger: str
    conversation: str
    pane: str
    workspace: str
    bound_at: str
    tmux_socket: str = ""
    pending: list[PendingSend] = field(default_factory=list)
    pane_id: str = ""
    pane_pid: int = 0

    @property
    def target(self) -> str:
        """The tmux target to use for the bound pane."""
        return self.pane_id or self.pane


def _binding_path(ledger: str) -> Path:
    key = hashlib.sha256(ledger.encode()).hexdigest()[:24]
    return state_home() / "bindings" / f"{key}.json"


def save_binding(binding: Binding) -> None:
    """Write the binding state file of the binding's ledger."""
    binding.ledger = str(Path(binding.ledger).resolve())
    write_private(_binding_path(binding.ledger), json.dumps(asdict(binding), indent=1))


@contextlib.contextmanager
def binding_lock(ledger: str) -> Generator[None, None, None]:
    """Hold the lock under which one ledger's binding file is read and rewritten.

    A send, a bind and a running watch are separate processes that change it.
    """
    path = _binding_path(ledger).with_suffix(".lock")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def update_pending(
    binding: Binding, change: Callable[[list[PendingSend]], list[PendingSend]]
) -> bool:
    """Apply `change` to the stored pending sends, under the lock.

    Only the pending list is changed. When the ledger was bound to another
    conversation or pane in the meantime, nothing is written: the sends of the
    old binding mean nothing for the new one, and writing would undo the bind.

    Returns:
        Whether the stored binding was still this one and was written.
    """
    with binding_lock(binding.ledger):
        try:
            stored = load_binding(Path(binding.ledger))
        except LeadError:
            return False
        if (stored.conversation, stored.pane) != (binding.conversation, binding.pane):
            return False
        stored.pending = change(stored.pending)
        save_binding(stored)
        binding.pending = stored.pending
        return True


def _pending_from(value: object) -> list[PendingSend]:
    entries: list[PendingSend] = []
    for item in as_list(value):
        data = as_dict(item)
        sent_at, before = data.get("sent_at"), data.get("steps_before")
        message_id = as_str(data.get("id"))
        if (
            message_id.startswith(LEAD_MESSAGE_ID_PREFIX)
            and isinstance(sent_at, (int, float))
            and isinstance(before, int)
        ):
            entries.append(
                PendingSend(
                    message_id,
                    as_str(data.get("sha256")),
                    float(sent_at),
                    max(0, before),
                    "queued" if data.get("state") == "queued" else "unknown",
                )
            )
    return entries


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
    pane_id, pane_pid = as_str(data.get("pane_id")), data.get("pane_pid")
    binding = Binding(
        ledger=as_str(data.get("ledger")),
        conversation=as_str(data.get("conversation")),
        pane=as_str(data.get("pane")),
        workspace=as_str(data.get("workspace")),
        bound_at=as_str(data.get("bound_at")),
        tmux_socket=as_str(data.get("tmux_socket")),
        pending=_pending_from(data.get("pending")),
        pane_id=pane_id if PANE_ID_RE.match(pane_id) else "",
        pane_pid=pane_pid if isinstance(pane_pid, int) and pane_pid > 0 else 0,
    )
    valid = (
        binding.ledger == resolved
        and UUID_RE.match(binding.conversation)
        and PANE_RE.match(binding.pane)
        and (not binding.tmux_socket or SOCKET_RE.match(binding.tmux_socket))
    )
    if not valid:
        raise LeadError(
            "this ledger's binding is not valid; run bind again", EXIT_BINDING
        )
    return binding


def list_summaries(client: Client) -> dict[str, dict[str, object]]:
    """The server's summary of every top-level conversation, by conversation id."""
    listing = client.call(
        LANGUAGE_SERVER, "GetAllCascadeTrajectories", {"excludeSubtrajectories": True}
    )
    summaries = as_dict(listing.get("trajectorySummaries"))
    return {name: as_dict(value) for name, value in summaries.items()}


@dataclass
class Session:
    """A bound conversation and, when RPC is usable, a client and its summary."""

    binding: Binding
    reason: str
    daemon: Daemon | None = None
    client: Client | None = None
    summaries: dict[str, dict[str, object]] = field(default_factory=dict)

    @property
    def summary(self) -> dict[str, object]:
        """The bound conversation's own summary."""
        return self.summaries.get(self.binding.conversation, {})

    @property
    def step_count(self) -> int:
        """Number of steps the server reports for the bound conversation."""
        count = self.summary.get("stepCount")
        return count if isinstance(count, int) and _valid_int(count, 0, 2**31) else 0


def open_session(binding: Binding, transport: Transport | None = None) -> Session:
    """Run the checks for the bound conversation and read its summary.

    The lock check runs before the first call, so a conversation the shared server
    does not hold is never touched.

    Args:
        binding: The bound conversation.
        transport: A verdict made moments ago, to use instead of checking again.
    """
    transport = transport or check_transport(binding.conversation)
    if transport.reason or transport.daemon is None:
        return Session(binding, transport.reason, transport.daemon)
    client = Client(transport.daemon)
    try:
        summaries = list_summaries(client)
    except RpcError as error:
        return Session(binding, str(error), transport.daemon)
    if binding.conversation not in summaries:
        reason = "the shared server does not list this conversation"
        return Session(binding, reason, transport.daemon)
    return Session(binding, "", transport.daemon, client, summaries)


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
    """Make conversation text safe to print on one line, cut to `width`.

    Secrets are removed before the cut, so a cut cannot leave half of one, and
    control characters are dropped, so text agy printed cannot drive the
    reader's terminal.
    """
    flat = " ".join(REDACT.clean(text).split())
    flat = "".join(ch for ch in flat if unicodedata.category(ch)[0] != "C")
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


def recent_steps(session: Session) -> list[dict[str, object]]:
    """The newest steps of the bound conversation, enough to compare with a pane."""
    return read_steps(session, max(0, session.step_count - MATCH_WINDOW_STEPS))


def tmux(socket_name: str, *arguments: str) -> tuple[int, str]:
    """Run tmux and return (exit status, stdout); 127 when tmux is missing."""
    tool = shutil.which("tmux")
    if tool is None:
        return 127, ""
    command = [tool, *(["-L", socket_name] if socket_name else []), *arguments]
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, timeout=TMUX_TIMEOUT_S, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return done.returncode, done.stdout


@dataclass(frozen=True)
class PaneView:
    """What a tmux pane runs, where, and what its visible screen shows.

    `screen` is the text; `raw` keeps the colour sequences, which are the only way
    to tell a placeholder in agy's input box from text someone typed.
    """

    command: str
    path: str
    screen: str
    raw: str
    pane_id: str = ""
    pid: int = 0


def strip_ansi(text: str) -> str:
    """Remove terminal colour and hyperlink sequences."""
    return ANSI_RE.sub("", text)


def read_pane(pane: str, socket_name: str) -> PaneView | None:
    """Read a pane's command, directory and visible screen, or None when it is gone."""
    fields = "#{pane_id}\t#{pane_pid}\t#{pane_current_command}\t#{pane_current_path}"
    code, facts = tmux(socket_name, "display-message", "-p", "-t", pane, fields)
    parts = facts.rstrip("\n").split("\t", 3)
    if code != 0 or len(parts) != 4 or not parts[1].isdigit():
        return None
    pane_id, pid, command, path = parts
    # The capture names the pane by its id: a session name given as the target
    # can match another session by prefix, and could do so differently now.
    target = pane_id if PANE_ID_RE.match(pane_id) else pane
    code, raw = tmux(socket_name, "capture-pane", "-p", "-e", "-J", "-t", target)
    if code != 0:
        return None
    return PaneView(command, path, strip_ansi(raw), raw, target, int(pid))


def _colours_only(row: str) -> str:
    """Drop every terminal sequence except colour changes."""
    return ANSI_RE.sub(
        lambda found: found.group() if found.group().endswith("m") else "", row
    )


def _typed_in(row: str) -> bool:
    """Whether an input-box row holds typed text, as opposed to a dim placeholder."""
    dim = marked = False
    for token in SGR_RE.split(_colours_only(row)):
        if token.startswith("\x1b["):
            codes = token[2:-1].split(";")
            position = 0
            while position < len(codes):
                code = codes[position]
                if code in ("38", "48"):
                    extended = codes[position + 1 : position + 2]
                    position += 4 if extended == ["2"] else 2
                    dim = dim and code != "38"
                elif code == "90":
                    dim = True
                elif code in ("", "0", "39") or (
                    code.isdigit() and (30 <= int(code) <= 37 or 91 <= int(code) <= 97)
                ):
                    dim = False
                position += 1
            continue
        for character in token:
            if character.isspace():
                continue
            if not marked and character == USER_MARK[0]:
                marked = True
            elif not dim:
                return True
    return False


def _box_rows(raw_screen: str) -> list[str] | None:
    """The rows of agy's input box with their colours, or None when it has no focus.

    The box is a marked row, then the indented rows of a draft too long for one
    row, between two rule rows, with at most the status bar below it. A
    question or the trust prompt takes the box's place, and the settings screen
    opens underneath a box that no longer has the focus; in both cases Enter
    would answer something else, so there is no box then.
    """
    rows = [row for row in raw_screen.splitlines() if strip_ansi(row).strip()]
    plain = [strip_ansi(row).rstrip() for row in rows]

    def ruled(index: int) -> bool:
        return plain[index].strip().startswith(RULE_PREFIX)

    for bottom in (len(plain) - 1, len(plain) - 2):
        if bottom < 2 or not ruled(bottom):
            continue
        top = bottom - 1
        while top > 0 and not ruled(top) and bottom - top <= MAX_BOX_ROWS:
            top -= 1
        if top == bottom - 1 or not ruled(top):
            continue
        first, rest = plain[top + 1], plain[top + 2 : bottom]
        marked = first == USER_MARK.rstrip() or first.startswith(USER_MARK)
        if marked and all(row.startswith("  ") for row in rest):
            return rows[top + 1 : bottom]
    return None


def input_box(raw_screen: str) -> str:
    """The state of agy's input box on a captured screen.

    Returns:
        "empty" (nothing typed; a placeholder may show), "text" or "absent".
    """
    rows = _box_rows(raw_screen)
    if rows is None:
        return "absent"
    return "text" if len(rows) > 1 or _typed_in(rows[0]) else "empty"


def box_holds(raw_screen: str, line: str) -> bool:
    """Whether the text in agy's input box is `line`, or the part of it that shows.

    Someone else's draft, or a draft with `line` appended to it, is not.
    """
    rows = _box_rows(raw_screen)
    if rows is None or not (len(rows) > 1 or _typed_in(rows[0])):
        return False
    first, *rest = (strip_ansi(row) for row in rows)
    shown, typed = squash(first[len(USER_MARK) :] + "".join(rest)), squash(line)
    enough = len(shown) >= min(len(typed), MIN_FRAGMENT_CHARS)
    return bool(shown) and enough and shown in typed


def squash(text: str) -> str:
    """Letters and digits of `text`, lower-cased.

    The TUI wraps, indents and decorates what it shows, so text is compared with
    everything else removed.
    """
    return "".join(ch for ch in text.lower() if ch.isalnum())


def visible_user_messages(screen: str) -> list[tuple[str, bool]]:
    """First rows of the user messages a screen shows, oldest first.

    agy marks a user message, a selected dialog option and its input box the same
    way; the last marked row is the box or the option, so it is left out. An
    empty box is the mark alone.

    Returns:
        (text, slashed) pairs. `slashed` rows began with a slash command and do
        not carry the lead's label: commands that agy handles itself are shown
        but never become steps. A path such as /tmp/x is not a command.
    """
    bare = USER_MARK.rstrip()
    marked = [
        line[len(USER_MARK) :]
        for line in screen.splitlines()
        if line.startswith(USER_MARK) or line.rstrip() == bare
    ]
    return [
        (text, bool(COMMAND_ROW_RE.match(text)) and not LEAD_TEXT_RE.match(text))
        for text in marked[:-1]
    ]


def _step_text(step: dict[str, object]) -> str:
    if "userInput" in step:
        return as_str(as_dict(step["userInput"]).get("userResponse"))
    if "plannerResponse" in step:
        return as_str(as_dict(step["plannerResponse"]).get("response"))
    return ""


def _said(text: str) -> str:
    """What a user message says, without its slash command and sender label.

    Both are the same for every lead message, so they identify nothing.
    """
    return squash(LABEL_RE.sub("", SLASH_PREFIX_RE.sub("", text, count=1), count=1))


def _agent_fragments(steps: list[dict[str, object]]) -> Iterator[str]:
    """Lines of the newest agent replies, long enough to identify them.

    Command lines are left out: two conversations in one repository run the
    same commands. A link is compared by its text, because the TUI does not
    show where it points.
    """
    counted = 0
    for step in reversed(steps):
        if "plannerResponse" not in step or not _step_text(step):
            continue
        counted += 1
        if counted > FRAGMENT_STEPS:
            return
        for line in _step_text(step).splitlines():
            # The pattern backtracks on long runs of brackets; a line is cut first.
            shown = MARKDOWN_LINK_RE.sub(r"\1", line[:MAX_REPLY_LINE_CHARS])
            piece = squash(shown)[:MAX_FRAGMENT_CHARS]
            if len(piece) >= MIN_AGENT_FRAGMENT_CHARS:
                yield piece


def match_screen(
    screen: str, steps: list[dict[str, object]], strict: bool = False
) -> str:
    """Compare a pane's screen with a conversation's newest steps.

    The newest user message the screen shows decides when there is one: it must
    be the conversation's newest user message. A row that began with a slash
    command and is not that message decides nothing, because it may be a command
    agy handled itself; a short row that is not that message decides nothing
    either. With no such row, a line of a recent agent reply has to be visible.
    `strict` is for binding: it wants the user message and a line of agy's reply
    to it, because two conversations can start from the same prompt.

    Returns:
        "match", "mismatch" (the screen shows a user message this conversation
        does not end with) or "undecidable".
    """
    users = [index for index, step in enumerate(steps) if "userInput" in step]
    newest = _said(_step_text(steps[users[-1]])) if users else ""
    flat = squash(screen)
    found = False
    for text, slashed in reversed(visible_user_messages(screen)):
        shown = _said(text)
        long_enough = len(shown) >= MIN_FRAGMENT_CHARS
        if newest and (shown == newest or (long_enough and newest.startswith(shown))):
            found = True
            break
        if slashed or not shown:
            continue
        return "mismatch" if long_enough else "undecidable"
    if found:
        reply = any(piece in flat for piece in _agent_fragments(steps[users[-1] + 1 :]))
        return "match" if reply or not strict else "undecidable"
    if strict:
        return "undecidable"
    recent = any(piece in flat for piece in _agent_fragments(steps))
    return "match" if recent else "undecidable"


def workspace_uris(summary: dict[str, object]) -> list[str]:
    """The workspace folder URIs of a conversation."""
    uris = [
        as_str(as_dict(entry).get("workspaceFolderAbsoluteUri"))
        for entry in as_list(summary.get("workspaces"))
    ]
    return [uri for uri in uris if uri]


def _uri_path(uri: str) -> str:
    parts = urlsplit(uri)
    return os.path.realpath(unquote(parts.path)) if parts.scheme == "file" else ""


def has_twin(session: Session) -> bool:
    """Whether another conversation could be mistaken for the bound one.

    A fork copies a conversation, so right after it both have the same last user
    message and the same workspace. Only the summaries are compared; no other
    conversation's steps are read.
    """
    mine = session.summary
    stamp = as_str(mine.get("lastUserInputTime"))
    uris = set(workspace_uris(mine))
    return any(
        name != session.binding.conversation
        and as_str(other.get("lastUserInputTime")) == stamp
        and uris & set(workspace_uris(other))
        for name, other in session.summaries.items()
    )


def binding_verdict(
    session: Session,
    view: PaneView | None,
    steps: list[dict[str, object]],
    strict: bool = False,
) -> tuple[str, str]:
    """Whether the pane shows the bound conversation.

    Returns:
        ("ok", ""), ("undecidable", reason) when nothing on the pane identifies
        the conversation, or ("lost", reason) when the pane is gone, runs
        something else, or shows another conversation.
    """
    binding = session.binding
    if view is None:
        return "lost", "the pane could not be read"
    if view.command != "agy":
        return "lost", "the pane is not running agy"
    if binding.pane_pid and view.pid != binding.pane_pid:
        return "lost", "the pane runs another agy process than the one that was bound"
    workspaces = {_uri_path(uri) for uri in workspace_uris(session.summary)} - {""}
    # An empty path would resolve to this process's own directory.
    if not view.path or os.path.realpath(view.path) not in workspaces:
        return "lost", "the pane's directory is not a workspace of the conversation"
    if not as_str(session.summary.get("lastUserInputTime")):
        return "undecidable", "the conversation has no user message to compare"
    if has_twin(session):
        return "lost", (
            "another conversation in this workspace has the same last user message "
            "(a fork?); bind again once they differ"
        )
    verdict = match_screen(view.screen, steps, strict)
    if verdict == "mismatch":
        return (
            "lost",
            "the pane shows a user message that is not in the bound conversation",
        )
    if verdict == "undecidable":
        return "undecidable", "nothing on the pane identifies the bound conversation"
    return "ok", ""


def verify_binding(
    session: Session, view: PaneView | None, steps: list[dict[str, object]]
) -> str:
    """Why the pane cannot be taken as showing the bound conversation, or ""."""
    return binding_verdict(session, view, steps)[1]


def _message_ids(steps: list[dict[str, object]]) -> dict[str, int]:
    found: dict[str, int] = {}
    for position, step in enumerate(steps):
        message_id = as_str(as_dict(step.get("userInput")).get("clientMessageId"))
        if message_id:
            found.setdefault(message_id, position)
    return found


def queued_message_ids(session: Session, wanted: set[str]) -> set[str] | None:
    """Which of `wanted` the server still holds as pending user messages.

    A message sent while a turn runs is not a step until agy takes it up. Until
    then it shows only in the state stream's first message, whose payload carries
    the message id.

    Returns:
        The ids found, or None when the stream could not be read.
    """
    if session.client is None:
        return None
    stream = session.client.stream(
        LANGUAGE_SERVER,
        "StreamAgentStateUpdates",
        {
            "conversationId": session.binding.conversation,
            "subscriberId": LEAD_MESSAGE_ID_PREFIX + uuid.uuid4().hex[:12],
        },
        read_timeout=SNAPSHOT_TIMEOUT_SECONDS,
    )
    deadline = time.monotonic() + SNAPSHOT_TIMEOUT_SECONDS
    first: dict[str, object] = {}
    try:
        for message in stream:
            if message or time.monotonic() >= deadline:
                first = message
                break
    except (StreamSilent, RpcError):
        return None
    finally:
        stream.close()
    if not first:
        return None
    update = as_dict(first.get("update"))
    pending = as_dict(update.get("pendingAgentMessagesUpdate"))
    found: set[str] = set()
    for entry in as_list(pending.get("pendingAgentMessages")):
        message = as_dict(entry)
        if message.get("sender") != "user":
            continue
        encoded = as_str(message.get("stepPayload"))
        try:
            payload = base64.b64decode(encoded + "=" * (-len(encoded) % 4))
        except (binascii.Error, ValueError):
            continue
        found.update(name for name in wanted if name.encode() in payload)
    return found


def reconcile_pending(session: Session) -> list[PendingSend]:
    """Forget pending sends that became steps or that the server dropped.

    The queue is read before the steps: a message agy takes up between the two
    reads is then still seen as queued, and found as a step next time.

    Returns:
        The entries that became steps since the last call.
    """
    binding = session.binding
    if not binding.pending:
        return []
    asked = {entry.id for entry in binding.pending}
    queued = queued_message_ids(session, asked)
    offset = min(entry.steps_before for entry in binding.pending)
    processed = _message_ids(read_steps(session, offset))
    checked_at = time.time()

    def settle(stored: list[PendingSend]) -> list[PendingSend]:
        keep: list[PendingSend] = []
        for entry in stored:
            recent = checked_at - entry.sent_at < UNCONFIRMED_HOLD_SECONDS
            if entry.id in processed:
                continue
            if entry.id not in asked or queued is None:
                keep.append(entry)
            elif entry.id in queued:
                entry.state = "queued"
                keep.append(entry)
            elif entry.state == "unknown" and recent:
                keep.append(entry)
        return keep

    done = [entry for entry in binding.pending if entry.id in processed]
    before = [(entry.id, entry.state) for entry in binding.pending]
    after = [(entry.id, entry.state) for entry in settle(list(binding.pending))]
    if after != before:
        update_pending(binding, settle)
    return done


def compose(kind: str, body: str) -> str:
    """The text agy receives: sender label, kind of message, then the body.

    Raises:
        LeadError: The body is empty, too long or holds control characters;
            nothing is sent.
    """
    text = body.strip()
    if not text:
        raise LeadError("not sent: the message body is empty")
    if len(text) > MAX_MESSAGE_CHARS:
        raise LeadError("not sent: the message body is too long")
    # Typed into a terminal, an escape or an interrupt character is a key press.
    if any(unicodedata.category(ch) == "Cc" and ch not in "\n\t" for ch in text):
        raise LeadError("not sent: the message body holds control characters")
    return f"{SENDER_LABEL} {KIND_LABELS[kind]}: {text}"


def read_body(source: str) -> str:
    """Read the message body from a file, or from stdin for "-"."""
    if source == "-":
        return sys.stdin.read()
    try:
        return Path(source).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise LeadError("not sent: the message file cannot be read") from None


def slash_command_info(session: Session, name: str) -> dict[str, object]:
    """agy's own definition of a slash command for the bound conversation.

    A slash command typed as text is not expanded on this path, so the definition
    is sent as a structured item. Workspace skills are listed only when the
    workspaces are passed.

    Raises:
        LeadError: agy does not offer the command; nothing is sent.
    """
    if session.client is None:
        raise NotSent(session.reason)
    reply = session.client.call(
        LANGUAGE_SERVER,
        "GetSlashCommands",
        {
            "cascadeId": session.binding.conversation,
            "workspaceUris": workspace_uris(session.summary),
        },
    )
    for command in as_list(reply.get("commands")):
        info = as_dict(as_dict(command).get("info"))
        if info.get("name") == name:
            return info
    raise LeadError(f"not sent: agy does not offer /{name} in this conversation")


@dataclass(frozen=True)
class SendFacts:
    """What one send command was asked to do, for the record."""

    ledger: str
    conversation: str
    kind: str
    slash: str
    when: str


def record_send(facts: SendFacts, entry: PendingSend, transport: str) -> bool:
    """Append one line about a send: facts and a hash, never the text.

    Returns:
        Whether the line was written.
    """
    line = json.dumps(
        {
            "time": utc_now(),
            "at": time.time(),
            "transport": transport,
            "ledger": facts.ledger,
            "conversation": facts.conversation,
            "kind": facts.kind,
            "slash": facts.slash,
            "when": facts.when,
            "sha256": entry.sha256,
            "id": entry.id or None,
            "result": entry.state,
            "step": entry.steps_before if entry.state == "processed" else None,
        }
    )
    path = state_home() / "sends.jsonl"
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(line + "\n")
    except OSError:
        logger.warning("the send record could not be written")
        return False
    return True


def typed_unconfirmed(ledger: str, digest: str) -> bool:
    """Whether this text was typed for this ledger and not yet seen on the pane."""
    try:
        text = (state_home() / "sends.jsonl").read_text(
            encoding="utf-8", errors="replace"
        )
    except OSError:
        return False
    for line in reversed(text.splitlines()[-RECENT_SEND_RECORDS:]):
        with contextlib.suppress(ValueError):
            record = as_dict(json.loads(line))
            at = record.get("at")
            if (record.get("ledger"), record.get("sha256")) != (ledger, digest):
                continue
            recent = isinstance(at, (int, float)) and (
                time.time() - at < UNCONFIRMED_HOLD_SECONDS
            )
            return record.get("result") == "typed-unconfirmed" and recent
    return False


def confirm_send(session: Session, entry: PendingSend) -> None:
    """Find out what became of a sent message and set `entry.state`.

    "processed" sets `steps_before` to the step index of the message, "queued"
    means the server holds it for after the running turn, and "unknown" means it
    showed up as neither within CONFIRM_SECONDS.
    """
    deadline = time.monotonic() + CONFIRM_SECONDS
    while True:
        with contextlib.suppress(RpcError):
            position = _message_ids(read_steps(session, entry.steps_before)).get(
                entry.id
            )
            if position is not None:
                entry.state = "processed"
                entry.steps_before += position
                return
            if queued_message_ids(session, {entry.id}):
                entry.state = "queued"
                return
        if time.monotonic() >= deadline:
            return
        time.sleep(CONFIRM_POLL_SECONDS)


def new_entry(session: Session, text: str) -> PendingSend:
    """A send that is about to be made, with the message id it will carry."""
    return PendingSend(
        LEAD_MESSAGE_ID_PREFIX + uuid.uuid4().hex,
        hashlib.sha256(text.encode()).hexdigest(),
        time.time(),
        session.step_count,
        "unknown",
    )


def post_message(
    session: Session, entry: PendingSend, text: str, route: SendFacts
) -> str:
    """Send one message over RPC and set `entry.state` to what became of it.

    Returns:
        "" when the call went through, else what failed without proving
        anything; the state is then "unknown".

    Raises:
        NotSent: The server certainly did not take the message.
        LeadError: agy does not offer the slash command; nothing was sent.
    """
    if session.client is None or session.daemon is None:
        raise NotSent(f"RPC is not usable ({session.reason})")
    try:
        info = slash_command_info(session, route.slash)
    except RpcError as error:
        raise NotSent(str(error)) from None
    body: dict[str, object] = {
        "cascadeId": session.binding.conversation,
        "items": [{"item": {"slashCommand": {"info": info}}}, {"text": f" {text}"}],
        "deliveryStrategy": DELIVERY[route.when],
        "clientMessageId": entry.id,
    }
    # The lock is looked at once more, right before the one call that acts.
    moved = _lock_reason(session.daemon, session.binding.conversation)
    if moved:
        raise NotSent(moved)
    try:
        session.client.call(
            LANGUAGE_SERVER, "SendUserCascadeMessage", body, SEND_TIMEOUT_SECONDS
        )
    except RpcError as error:
        if error.undelivered:
            raise NotSent(str(error)) from None
        return str(error)
    confirm_send(session, entry)
    return ""


def send_over_rpc(session: Session, facts: SendFacts, text: str) -> int:
    """Send `text` to the bound conversation and report what became of it.

    The send is written to the binding before it is made, so that whatever
    happens afterwards the same text is not sent a second time.

    Raises:
        NotSent: RPC is unusable or the server certainly did not take the message.
        LeadError: The binding no longer matches the pane (EXIT_BINDING), the same
            text is still pending, or delivery could not be confirmed
            (EXIT_UNCERTAIN). None of these may be followed by another send.
    """
    binding = session.binding
    if session.client is None:
        raise NotSent(f"RPC is not usable ({session.reason})")
    entry = new_entry(session, text)
    try:
        view = read_pane(binding.target, binding.tmux_socket)
        reason = verify_binding(session, view, recent_steps(session))
        if reason:
            raise LeadError(f"not sent: {reason}", EXIT_BINDING)
        reconcile_pending(session)
    except RpcError as error:
        raise NotSent(str(error)) from None

    def without(stored: list[PendingSend]) -> list[PendingSend]:
        return [old for old in stored if old.id != entry.id]

    def add(stored: list[PendingSend]) -> list[PendingSend]:
        if any(old.sha256 == entry.sha256 for old in stored):
            raise LeadError("not sent: the same message is still queued or unconfirmed")
        return [*stored, entry]

    if not update_pending(binding, add):
        raise LeadError(
            "not sent: the ledger was bound again while sending", EXIT_BINDING
        )
    try:
        failure = post_message(session, entry, text, facts)
    except LeadError:
        update_pending(binding, without)
        raise
    except Exception:  # noqa: BLE001
        # The call may have gone out; the pending entry stays and guards the text.
        raise LeadError(
            "delivery unknown (the helper failed while sending); do not resend, "
            "read tail and the pane",
            EXIT_UNCERTAIN,
        ) from None
    record_send(facts, entry, "rpc")
    try:
        if entry.state == "processed":
            update_pending(binding, without)
        else:
            update_pending(binding, lambda stored: [*without(stored), entry])
    except OSError:
        raise LeadError(
            "sent, but the result could not be stored; do not resend, "
            "read tail and the pane",
            EXIT_UNCERTAIN,
        ) from None
    if entry.state == "processed":
        emit(f"accepted step={entry.steps_before}")
        return EXIT_OK
    if entry.state == "queued":
        emit("accepted queued")
        return EXIT_OK
    detail = failure or "accepted by the server, but neither processed nor queued"
    raise LeadError(
        f"delivery unknown ({detail}); do not resend, read tail and the pane",
        EXIT_UNCERTAIN,
    )


def _run_text(command: list[str], cwd: Path | None = None) -> str:
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=HOSTING_TIMEOUT_S,
            check=False,
            cwd=cwd,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def hosting_state(repo: Path) -> str:
    """The head of `main` on origin and the open pull requests with their heads.

    Returns:
        For example "main=0123abcd open=[12:feedface]", or "" when origin cannot
        be read. The pull requests show as "?" when gh cannot list them.
    """
    git, gh = shutil.which("git"), shutil.which("gh")
    if git is None:
        return ""
    head = _run_text([git, "-C", str(repo), "ls-remote", "origin", "refs/heads/main"])
    if not re.match(r"[0-9a-f]{8}", head):
        return ""
    pulls = "?"
    listing = (
        _run_text([gh, "pr", "list", "--json", "number,headRefOid"], repo) if gh else ""
    )
    with contextlib.suppress(ValueError):
        entries = [as_dict(entry) for entry in as_list(json.loads(listing))]
        pulls = ",".join(
            f"{entry['number']}:{as_str(entry.get('headRefOid'))[:8]}"
            for entry in entries
            if _valid_int(entry.get("number"), 1, 2**31)
        )
    return f"main={head[:8]} open=[{pulls}]"


def _clock(now: float, zone: bool = False) -> str:
    return time.strftime("%H:%M:%S %Z" if zone else "%H:%M:%S", time.localtime(now))


def _basic_state(summary: dict[str, object]) -> str:
    return run_state(summary).split(" ")[0]


def _box_words(view: PaneView) -> str:
    return {"empty": "empty", "text": "has text"}.get(input_box(view.raw), "not shown")


def _digest(view: PaneView | None) -> str:
    return hashlib.sha256(view.screen.encode()).hexdigest() if view else ""


class StateFeed:
    """Follows one conversation's state stream in a background thread.

    The stream says the moment agy's run state or its queue of pending messages
    changes, many times a second while a turn runs. Only the fact that something
    changed is passed on, once per change of state; what the state is gets read
    from the conversation list, which also knows about background work. Silence
    is normal for an idle conversation and also what a dead stream looks like,
    so it is never taken for a state: the feed ends and is started again.
    """

    def __init__(self, client: Client, conversation: str) -> None:
        self.conversation = conversation
        self._client = client
        self._events: queue.Queue[tuple[str, str]] = queue.Queue()
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._follow, daemon=True)
        self._thread.start()

    @property
    def alive(self) -> bool:
        """Whether the stream is still being read or events wait to be taken."""
        return self._thread.is_alive() or not self._events.empty()

    def stop(self) -> None:
        """End the thread at the stream's next message, or when it falls silent."""
        self._stopped.set()

    def _follow(self) -> None:
        status = ""
        request: dict[str, object] = {
            "conversationId": self.conversation,
            "subscriberId": LEAD_MESSAGE_ID_PREFIX + uuid.uuid4().hex[:12],
        }
        stream = self._client.stream(
            LANGUAGE_SERVER, "StreamAgentStateUpdates", request, STREAM_SILENCE_SECONDS
        )
        try:
            with contextlib.closing(stream):
                for message in stream:
                    if self._stopped.is_set():
                        return
                    update = as_dict(message.get("update"))
                    current = _suffix(update.get("status"), "CASCADE_RUN_STATUS_")
                    if current not in ("unknown", status):
                        status = current
                        self._events.put(("status", current))
                    if "pendingAgentMessagesUpdate" in update:
                        self._events.put(("pending", ""))
            self._events.put(("ended", ""))
        except StreamSilent:
            self._events.put(("silent", ""))
        except RpcError as error:
            self._events.put(("failed", error.code or "connection"))
        except LeadError:
            self._events.put(("failed", "refused"))
        except Exception:  # noqa: BLE001
            # A frame the parser cannot take must end the feed, not print a
            # traceback from a thread.
            self._events.put(("failed", "unreadable"))

    def wait(self, timeout: float) -> list[tuple[str, str]]:
        """Wait up to `timeout` for an event, then return all that are there."""
        events: list[tuple[str, str]] = []
        try:
            events.append(self._events.get(timeout=timeout))
            while True:
                events.append(self._events.get_nowait())
        except queue.Empty:
            return events


@dataclass(frozen=True)
class WatchOptions:
    """What one watch looks at."""

    ledger: Path
    repo: Path
    pane: str
    tmux_socket: str = ""


class Watch:
    """Prints one line per event about an agy run and nothing in between.

    Events are new ledger lines, changes of `main` and the pull requests, agy's
    run state once it lasted, a step that waits for an answer, what became of a
    queued lead message, a binding that stopped matching, the loss of the RPC
    path, and a pane that stopped changing. A line states facts; conversation
    text is never printed. What was last seen is kept per ledger, so a start
    after a gap reports what changed while nothing was watching.
    """

    def __init__(self, options: WatchOptions) -> None:
        self.options = options
        self.events = 0
        ledger = str(options.ledger.resolve())
        key = hashlib.sha256(ledger.encode()).hexdigest()[:24]
        self._ledger = ledger
        self._state_path = state_home() / "watch" / f"{key}.json"
        self._lines = 0
        self._hosted = ""
        self._steps = 0
        self._rpc = False
        self._reported = self._candidate = ""
        self._candidate_since = 0.0
        self._waiting: tuple[str, ...] = ()
        self._queued_told = self._binding_lost = self._pane_gone = self._quiet = False
        self._digest = ""
        self._changed = 0.0
        self._next_hosting = self._next_binding = 0.0
        self._feed: StateFeed | None = None
        self._transport: Transport | None = None
        self._transport_for = ("", 0.0)
        self._stream_failed = False
        self._next_feed = 0.0

    def _say(self, topic: str, now: float, text: str) -> None:
        emit(f"{topic} {_clock(now)}: {text}")
        self.events += 1

    def _ledger_lines(self) -> list[str] | None:
        try:
            text = self.options.ledger.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        return text.splitlines()

    def _session(self, now: float) -> tuple[Session | None, str]:
        """The bound conversation's session, with the lock check made at most
        every TRANSPORT_EVERY_SECONDS while the server stays the same."""
        try:
            binding = load_binding(self.options.ledger)
            server = repr(load_daemon())
        except LeadError as error:
            self._transport = None
            return None, str(error)
        conversation, checked = self._transport_for
        # The clock can be set back; a verdict from the future is not fresh.
        fresh = 0 <= now - checked < TRANSPORT_EVERY_SECONDS
        if (
            self._transport is None
            or not fresh
            or conversation != binding.conversation + server
        ):
            self._transport = check_transport(binding.conversation)
            self._transport_for = (binding.conversation + server, now)
        session = open_session(binding, self._transport)
        if session.client is None:
            self._transport = None
            return None, session.reason
        return session, ""

    def _save(self, now: float) -> None:
        state = {
            "ledger": self._ledger,
            "lines": self._lines,
            "hosted": self._hosted,
            "steps": self._steps,
            "seen_at": now,
        }
        write_private(self._state_path, json.dumps(state))

    def _earlier(self) -> dict[str, object]:
        try:
            state = as_dict(json.loads(self._state_path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return {}
        return state if state.get("ledger") == self._ledger else {}

    def arm(self, now: float) -> None:
        """Print the starting facts and what changed since the last watch ended."""
        earlier = self._earlier()
        lines = self._ledger_lines() or []
        self._lines = len(lines)
        self._hosted = hosting_state(self.options.repo)
        session, reason = self._session(now)
        view = read_pane(self.options.pane, self.options.tmux_socket)
        facts = ["transport rpc" if session else f"transport pane ({reason})"]
        if session:
            self._rpc = True
            self._steps = session.step_count
            self._reported = self._candidate = _basic_state(session.summary)
            facts += [
                f"conversation {session.binding.conversation[:8]}",
                f"agy {self._reported}",
                f"steps {self._steps}",
            ]
        facts += [f"ledger lines={self._lines}", self._hosted or "hosting unread"]
        facts.append(f"pane: input box {_box_words(view)}" if view else "pane: gone")
        seen = earlier.get("seen_at")
        gap = isinstance(seen, (int, float))
        facts.append(f"unwatched for {int(now - seen)}s" if gap else "no earlier state")
        emit(f"armed {_clock(now, zone=True)}: " + "; ".join(facts))
        self._candidate_since = self._changed = now
        self._digest = _digest(view)
        self._pane_gone = view is None
        self._next_hosting = now + HOSTING_EVERY_SECONDS
        self._next_binding = now + BINDING_EVERY_SECONDS
        if gap:
            self._catch_up(earlier, lines, bool(session))
        if not self._hosted:
            self._hosted = as_str(earlier.get("hosted"))
        self._follow(now, session)
        self._save(now)

    def _catch_up(
        self, earlier: dict[str, object], lines: list[str], rpc: bool
    ) -> None:
        before = earlier.get("lines")
        if isinstance(before, int) and len(lines) > before >= 0:
            missed = len(lines) - before
            if missed > MAX_CATCHUP_LINES:
                emit(
                    f"ledger while unwatched: {missed} new lines, the last "
                    f"{MAX_CATCHUP_LINES} follow; read the others in the file"
                )
            for line in lines[-min(missed, MAX_CATCHUP_LINES) :]:
                emit(f"ledger (while unwatched): {clip(line, LEDGER_LINE_CHARS)}")
                self.events += 1
        elif isinstance(before, int) and len(lines) < before:
            emit(
                f"ledger while unwatched: line count fell from {before} to "
                f"{len(lines)}; the file was rewritten, read it"
            )
            self.events += 1
        hosted = as_str(earlier.get("hosted"))
        if hosted and self._hosted and hosted != self._hosted:
            emit(f"hosting (while unwatched): {self._hosted} (was {hosted})")
            self.events += 1
        steps = earlier.get("steps")
        if rpc and isinstance(steps, int) and 0 < steps < self._steps:
            emit(f"agy (while unwatched): steps {steps} -> {self._steps}")
            self.events += 1

    def wait(self, timeout: float) -> list[tuple[str, str]]:
        """Wait for the state stream to report a change, at most `timeout`."""
        if self._feed is not None and self._feed.alive:
            return self._feed.wait(timeout)
        time.sleep(timeout)
        return []

    def _follow(self, now: float, session: Session | None) -> None:
        """Keep one feed running for the conversation RPC is usable for."""
        usable = session is not None and session.client is not None
        conversation = session.binding.conversation if session and usable else ""
        feed = self._feed
        if feed is not None and feed.conversation != conversation:
            feed.stop()
            feed = self._feed = None
        if session is None or session.client is None:
            return
        if feed is None or (not feed.alive and now >= self._next_feed):
            self._feed = StateFeed(session.client, conversation)

    def _heard(self, now: float, happened: list[tuple[str, str]]) -> None:
        for kind, detail in happened:
            if kind == "failed":
                if not self._stream_failed:
                    self._say(
                        "stream",
                        now,
                        f"failed ({detail}); agy's state is read from the list",
                    )
                self._stream_failed = True
                self._next_feed = now + STREAM_RETRY_SECONDS
            elif kind == "ended":
                self._next_feed = now + STREAM_RETRY_SECONDS
            elif kind in ("status", "pending"):
                self._stream_failed = False

    def tick(self, now: float, happened: list[tuple[str, str]] | None = None) -> None:
        """Look once at the ledger, the hosting service, agy and the pane.

        Args:
            now: The time of this look.
            happened: What the state stream reported since the last look.
        """
        self._heard(now, happened or [])
        self._watch_ledger(now)
        if now >= self._next_hosting:
            self._next_hosting = now + HOSTING_EVERY_SECONDS
            hosted = hosting_state(self.options.repo)
            if hosted and hosted != self._hosted:
                self._say("hosting", now, f"{hosted} (was {self._hosted or 'unread'})")
                self._hosted = hosted
        view = read_pane(self.options.pane, self.options.tmux_socket)
        session, reason = self._session(now)
        if session:
            try:
                self._watch_agy(now, session, view)
            except RpcError as error:
                session, reason = None, str(error)
                self._transport = None
        if self._rpc and session is None:
            self._say("transport", now, f"rpc lost ({reason}); watching the pane only")
        elif session and not self._rpc:
            self._say("transport", now, "rpc again")
        self._rpc = session is not None
        self._follow(now, session)
        self._watch_pane(now, view)
        self._save(now)

    def _watch_ledger(self, now: float) -> None:
        lines = self._ledger_lines()
        if lines is None:
            return
        if len(lines) > self._lines:
            for line in lines[self._lines :]:
                emit(f"ledger: {clip(line, LEDGER_LINE_CHARS)}")
                self.events += 1
        elif len(lines) < self._lines:
            self._say(
                "ledger",
                now,
                f"line count fell from {self._lines} to {len(lines)}; "
                "the file was rewritten, read it",
            )
        self._lines = len(lines)

    def _watch_agy(self, now: float, session: Session, view: PaneView | None) -> None:
        state, steps = _basic_state(session.summary), session.step_count
        if not self._rpc:
            self._reported = self._candidate = state
            self._candidate_since = now
            self._steps = steps
        if state != self._candidate:
            self._candidate, self._candidate_since = state, now
        lasted = now - self._candidate_since >= STATE_HOLD_SECONDS
        if lasted and self._candidate != self._reported:
            grew = f" (steps {self._steps} -> {steps})" if steps > self._steps else ""
            self._say("agy", now, state + (grew if state == "idle" else ""))
            self._reported, self._steps = state, steps
        elif lasted and state == "idle" and steps > self._steps:
            self._say("agy", now, f"ran briefly (steps {self._steps} -> {steps})")
            self._steps = steps
        waiting = tuple(sorted(waiting_kinds(session.summary)))
        if waiting and waiting != self._waiting:
            self._say("agy", now, f"waiting for an answer ({', '.join(waiting)})")
        self._waiting = waiting
        for _ in reconcile_pending(session):
            self._say("lead message", now, "processed")
        queued = any(entry.state == "queued" for entry in session.binding.pending)
        stuck = queued and lasted and state == "idle"
        if stuck and not self._queued_told:
            self._say("lead message", now, "still queued although agy is idle")
        self._queued_told = stuck
        if now >= self._next_binding:
            self._next_binding = now + BINDING_EVERY_SECONDS
            verdict, why = binding_verdict(session, view, recent_steps(session))
            if verdict == "lost" and not self._binding_lost:
                self._say("binding", now, f"lost ({why})")
                self._binding_lost = True
            elif verdict == "ok" and self._binding_lost:
                self._say("binding", now, "matches again")
                self._binding_lost = False

    def _watch_pane(self, now: float, view: PaneView | None) -> None:
        if view is None:
            if not self._pane_gone:
                self._say("pane", now, "gone")
            self._pane_gone = True
            return
        self._pane_gone = False
        digest = _digest(view)
        if digest != self._digest:
            self._digest, self._changed, self._quiet = digest, now, False
        elif not self._quiet and now - self._changed >= QUIET_AFTER_SECONDS:
            quiet = int(now - self._changed)
            self._say("pane", now, f"quiet for {quiet}s; input box {_box_words(view)}")
            self._quiet = True


def cmd_watch(args: argparse.Namespace) -> int:
    """Watch an agy run until interrupted, or until the first event with --once."""
    if not PANE_RE.match(args.pane):
        raise LeadError("that is not a tmux pane target")
    if args.tmux_socket and not SOCKET_RE.match(args.tmux_socket):
        raise LeadError("that is not a tmux socket name")
    options = WatchOptions(
        Path(args.ledger), Path(args.repo), args.pane, args.tmux_socket
    )
    watch = Watch(options)
    watch.arm(time.time())
    with contextlib.suppress(KeyboardInterrupt):
        while not (args.once and watch.events):
            started = time.monotonic()
            happened = watch.wait(WATCH_TICK_SECONDS)
            # A running turn changes state many times a second; look at most
            # once in a while however often the stream speaks.
            early = WATCH_MIN_TICK_SECONDS - (time.monotonic() - started)
            if happened and early > 0:
                time.sleep(early)
            watch.tick(time.time(), happened)
    return EXIT_OK


def run_agy(*arguments: str) -> int:
    """Run the agy command line; its exit status, or 127 when agy is missing."""
    tool = shutil.which("agy")
    if tool is None:
        return 127
    try:
        done = subprocess.run(
            [tool, *arguments], capture_output=True, timeout=60.0, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return 1
    return done.returncode


def confirm_build(daemon: Daemon) -> None:
    """Record the server's build as one RPC may be used with."""
    path = state_home() / "confirmed-builds.json"
    try:
        stored = as_list(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        stored = []
    entry = {"version": daemon.version, "binaryId": daemon.binary_id}
    builds = [item for item in stored if isinstance(item, dict) and item != entry]
    write_private(path, json.dumps([*builds, entry], indent=1))


class SelfTest:
    """Checks a running agy build against what the RPC path relies on.

    RPC is safe only while three things hold that an agy release can change
    without notice: the server alone holds the lock of a conversation a TUI
    attached to it shows, a message sent over RPC appears on that TUI, and a
    conversation of a TUI started with --no-server is neither listed by the
    server nor locked by it. The test starts one TUI of each kind on its own
    tmux server, in its own directory, and checks those and the shapes the helper
    parses. The standalone conversation is only looked at, never called.
    """

    def __init__(self, daemon: Daemon, model: str) -> None:
        self.daemon = daemon
        self.client = Client(daemon)
        self.model = model
        self.workspace = state_home() / "selftest-workspace"
        self.socket_name = f"agy-lead-selftest-{os.getpid()}"
        self.created: list[str] = []

    def _until(self, probe: Callable[[], object], failure: str) -> object:
        deadline = time.monotonic() + SELFTEST_WAIT_SECONDS
        while True:
            found = probe()
            if found:
                return found
            if time.monotonic() >= deadline:
                raise LeadError(failure, EXIT_FAILED)
            time.sleep(SELFTEST_POLL_SECONDS)

    def _start(self, name: str, mode: str) -> None:
        command = shlex.join(["agy", mode, "--model", self.model, "-i", FIRST_PROMPT])
        size = ("-x", "160", "-y", "50")
        code, _ = tmux(
            self.socket_name,
            "new-session",
            "-d",
            "-s",
            name,
            *size,
            "-c",
            str(self.workspace),
            command,
        )
        if code != 0:
            raise LeadError("tmux could not start a session", EXIT_FAILED)
        deadline = time.monotonic() + SELFTEST_WAIT_SECONDS / 4
        while time.monotonic() < deadline:
            view = read_pane(name, self.socket_name)
            if view and TRUST_PROMPT in view.screen:
                tmux(self.socket_name, "send-keys", "-t", name, "Enter")
                return
            if view and input_box(view.raw) != "absent":
                return
            time.sleep(SELFTEST_POLL_SECONDS)

    def _session(self, conversation: str) -> Session:
        binding = Binding(
            ledger="",
            conversation=conversation,
            pane="attached",
            workspace=str(self.workspace),
            bound_at="",
            tmux_socket=self.socket_name,
        )
        return Session(
            binding, "", self.daemon, self.client, list_summaries(self.client)
        )

    def _new_listed(self, known: set[str]) -> str:
        here = os.path.realpath(self.workspace)
        for name, entry in list_summaries(self.client).items():
            paths = {_uri_path(uri) for uri in workspace_uris(entry)}
            if name not in known and UUID_RE.match(name) and here in paths:
                return name
        return ""

    def _new_lock(self, known: set[str], holder: int) -> str:
        for path in (agy_home() / "presence").glob("*.lock"):
            mine = path.name not in known and UUID_RE.match(path.stem)
            if mine and lock_holders(path) == [holder]:
                return path.stem
        return ""

    def _idle(self, conversation: str) -> None:
        self._until(
            lambda: run_state(self._session(conversation).summary) == "idle",
            "timed out waiting for agy to become idle",
        )

    def _post(self, conversation: str, body: str) -> PendingSend:
        text = compose("advice", body)
        session = self._session(conversation)
        entry = new_entry(session, text)
        post_message(
            session, entry, text, SendFacts("", conversation, "advice", "boost", "idle")
        )
        return entry

    def _shows(self, *words: str) -> bool:
        view = read_pane("attached", self.socket_name)
        return view is not None and all(
            squash(word) in squash(view.screen) for word in words
        )

    def run(self) -> None:
        """Run every check in order; the first one that fails ends the test.

        Raises:
            LeadError: What did not hold.
        """
        self.workspace.mkdir(parents=True, exist_ok=True, mode=0o700)
        presence = agy_home() / "presence"
        known = set(list_summaries(self.client))
        self._start("attached", "--server")
        conversation = str(
            self._until(
                lambda: self._new_listed(known),
                "timed out waiting for the attached conversation",
            )
        )
        self.created.append(conversation)
        self._idle(conversation)
        if lock_holders(presence / f"{conversation}.lock") != [self.daemon.pid]:
            raise LeadError(
                "the attached conversation's lock is not held by the server alone",
                EXIT_FAILED,
            )
        emit("ok: the attached conversation's lock is held by the server alone")
        session = self._session(conversation)
        view = read_pane("attached", self.socket_name)
        verdict, why = binding_verdict(session, view, recent_steps(session))
        if verdict != "ok":
            raise LeadError(
                f"the pane does not match the attached conversation ({why})",
                EXIT_FAILED,
            )
        emit("ok: the pane matches the attached conversation")
        # The reply is a word the message does not contain, so that the message
        # on the screen cannot pass for the reply.
        nonce, rest = uuid.uuid4().hex[:6].upper(), uuid.uuid4().hex[:6].upper()
        asked = f"{nonce} immediately followed by {rest}"
        first = self._post(conversation, f"reply with one word: {asked}.")
        if first.state != "processed":
            raise LeadError(
                "a message sent while agy is idle was not processed", EXIT_FAILED
            )
        self._until(
            lambda: self._shows(asked, nonce + rest),
            "the sent message and agy's reply to it do not both show on the TUI",
        )
        emit(
            "ok: a message sent while agy is idle is processed, and it and the "
            "reply show on the TUI"
        )
        self._idle(conversation)
        self._post(
            conversation,
            "run `sleep 12` in the foreground and wait for it to exit, "
            "then reply with the single word TWO.",
        )
        queued = self._post(conversation, f"reply with the single word THREE{nonce}.")
        if queued.state != "queued":
            raise LeadError(
                f"a message sent during a turn was not queued ({queued.state})",
                EXIT_FAILED,
            )
        self._until(
            lambda: (
                queued.id
                in _message_ids(
                    read_steps(self._session(conversation), queued.steps_before)
                )
            ),
            "timed out waiting for the queued message to be processed",
        )
        emit("ok: a message sent during a turn is queued, then processed")
        locks = {path.name for path in presence.glob("*.lock")}
        self._start("standalone", "--no-server")
        code, pid = tmux(
            self.socket_name, "display-message", "-p", "-t", "standalone", "#{pane_pid}"
        )
        if code != 0 or not pid.strip().isdigit():
            raise LeadError("tmux could not read the standalone pane", EXIT_FAILED)
        solo = str(
            self._until(
                lambda: self._new_lock(locks, int(pid)),
                "timed out waiting for the standalone conversation's lock",
            )
        )
        self.created.append(solo)
        if solo in list_summaries(self.client) or not _lock_reason(self.daemon, solo):
            raise LeadError(
                "the shared server lists a conversation a standalone agy created",
                EXIT_FAILED,
            )
        emit("ok: a standalone conversation is not listed and holds its own lock")

    def clean_up(self) -> None:
        """End both sessions and delete the conversations this test created."""
        tmux(self.socket_name, "kill-server")
        # tmux can leave the socket of a killed server behind.
        folder = Path(os.environ.get("TMUX_TMPDIR") or "/tmp") / f"tmux-{os.getuid()}"
        with contextlib.suppress(OSError):
            (folder / self.socket_name).unlink()
        if self.created:
            time.sleep(SELFTEST_SETTLE_SECONDS)
            run_agy("conversations", "clean", "--yes", *self.created)


def cmd_selftest(args: argparse.Namespace) -> int:
    """Check the running agy build and, when everything holds, allow RPC for it."""
    if not args.yes:
        raise LeadError(
            "selftest starts two throwaway agy sessions, answers the trust prompt of "
            "its own scratch directory and spends model calls; pass --yes to run it",
            EXIT_FAILED,
        )
    daemon = load_daemon()
    if not pid_alive(daemon.pid) or listener_pids(daemon.port) != [daemon.pid]:
        raise LeadError("the shared agy server is not running", EXIT_FAILED)
    # Two runs would share the scratch directory and could take, message and
    # delete each other's throwaway conversation.
    state_home().mkdir(parents=True, exist_ok=True, mode=0o700)
    guard = os.open(state_home() / "selftest.lock", os.O_RDWR | os.O_CREAT, 0o600)
    failure = ""
    try:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise LeadError("another selftest is running", EXIT_FAILED) from None
        test = SelfTest(daemon, args.model)
        try:
            test.run()
        except LeadError as error:
            failure = str(error)
        finally:
            test.clean_up()
    finally:
        os.close(guard)
    build = f"agy {daemon.version} (build {daemon.binary_id})"
    if failure:
        emit(f"failed: {failure}")
        emit(f"not confirmed: {build} keeps using send-keys")
        return EXIT_FAILED
    confirm_build(daemon)
    emit(f"confirmed: {build} may use RPC")
    return EXIT_OK


def cmd_bind(args: argparse.Namespace) -> int:
    """Bind a ledger to a conversation after checking that the pane shows it."""
    if not PANE_RE.match(args.pane):
        raise LeadError("that is not a tmux pane target", EXIT_BINDING)
    if args.tmux_socket and not SOCKET_RE.match(args.tmux_socket):
        raise LeadError("that is not a tmux socket name", EXIT_BINDING)
    ledger = Path(args.ledger)
    if not ledger.is_file():
        raise LeadError("the ledger file does not exist", EXIT_BINDING)
    binding = Binding(
        ledger=str(ledger.resolve()),
        conversation=args.conversation,
        pane=args.pane,
        workspace="",
        bound_at=utc_now(),
        tmux_socket=args.tmux_socket,
    )
    session = open_session(binding)
    if session.client is None:
        raise LeadError(f"cannot bind: {session.reason}", EXIT_BINDING)
    view = read_pane(binding.pane, binding.tmux_socket)
    verdict, reason = binding_verdict(session, view, recent_steps(session), strict=True)
    if verdict != "ok" or view is None:
        raise LeadError(f"cannot bind: {reason}", EXIT_BINDING)
    binding.workspace = os.path.realpath(view.path)
    binding.pane_id = view.pane_id if PANE_ID_RE.match(view.pane_id) else ""
    binding.pane_pid = view.pid
    with binding_lock(binding.ledger):
        with contextlib.suppress(LeadError):
            earlier = load_binding(ledger)
            if earlier.conversation == binding.conversation:
                binding.pending = earlier.pending
        save_binding(binding)
    emit(f"bound {binding.conversation[:8]} to pane {binding.pane}")
    return EXIT_OK


@dataclass(frozen=True)
class KeysTarget:
    """The pane a message may be typed into, and the binding it must agree with."""

    pane: str
    socket_name: str
    binding: Binding | None = None


def _open_in(bound: Binding, view: PaneView) -> None:
    """Refuse typing unless the bound conversation is open where the pane is.

    agy releases a conversation's lock the moment its TUI leaves it (/clear,
    /fork, /resume), while the pane's process and directory stay the same. So
    the lock has to be held, and by the shared server or the pane's own agy.

    Raises:
        LeadError: The lock is not held that way, or its holder cannot be read.
    """
    holders = lock_holders(agy_home() / "presence" / f"{bound.conversation}.lock")
    if holders is None:
        raise LeadError(
            "not sent: the holder of the bound conversation's lock could not be "
            "read (lsof)"
        )
    if not holders:
        raise LeadError(
            "not sent: no agy has the bound conversation open; bind again",
            EXIT_BINDING,
        )
    server = 0
    with contextlib.suppress(LeadError):
        server = load_daemon().pid
    if not all(pid == server or runs_under(pid, view.pid) for pid in holders):
        raise LeadError(
            "not sent: the bound conversation is open in another agy than the pane's",
            EXIT_BINDING,
        )


def _typable(target: KeysTarget, facts: SendFacts, text: str, why: str) -> PaneView:
    """Check every condition for typing; return the pane as it is now.

    Raises:
        LeadError: A condition does not hold. Nothing was typed.
    """
    if facts.when == "next":
        raise LeadError(f"not sent: send-keys cannot interrupt a running turn ({why})")
    if "\n" in text or "\t" in text:
        raise LeadError(f"not sent: only one line can be typed into the pane ({why})")
    view = read_pane(target.pane, target.socket_name)
    if view is None:
        raise LeadError("not sent: the pane could not be read")
    if view.command != "agy":
        raise LeadError("not sent: the pane is not running agy")
    bound = target.binding
    if bound and (
        (bound.pane_pid and view.pid != bound.pane_pid)
        or os.path.realpath(view.path or os.sep) != bound.workspace
    ):
        raise LeadError(
            "not sent: the pane is not the agy this ledger was bound to", EXIT_BINDING
        )
    if bound:
        _open_in(bound, view)
        # Finding the lock's holder takes seconds; the owner can have started
        # to type, or a question can have opened, in the meantime.
        again = read_pane(view.pane_id or target.pane, target.socket_name)
        if again is None or (again.command, again.pid) != (view.command, view.pid):
            raise LeadError("not sent: the pane changed during the checks")
        view = again
    box = input_box(view.raw)
    if box == "absent":
        raise LeadError(
            "not sent: agy's input box is not visible (a dialog may be open)"
        )
    if box == "text":
        raise LeadError("not sent: the input line is not empty")
    return view


def send_over_keys(
    target: KeysTarget, facts: SendFacts, text: str, why: str
) -> PendingSend:
    """Type the message into agy's pane when that cannot do harm.

    Nothing is typed unless the pane runs agy (for a bound ledger, the agy that
    was bound, with the bound conversation open) and shows an empty input box,
    the message is one line, and no interruption was asked for: typed text
    cannot interrupt a turn, a newline would submit early, and Enter in a dialog
    answers the dialog. The text is typed once. Enter is pressed only while the
    input box holds that text and nothing else, and a stuck line gets one more
    Enter only.

    Returns:
        The send, with state "typed" or "typed-unconfirmed".

    Raises:
        LeadError: A condition does not hold; nothing was typed.
    """
    view = _typable(target, facts, text, why)
    digest = hashlib.sha256(text.encode()).hexdigest()
    entry = PendingSend("", digest, time.time(), 0, "typed-unconfirmed")
    # The record is what stops a second typing of the same text.
    if not record_send(facts, entry, "send-keys"):
        raise LeadError("not sent: the send could not be recorded")
    emit(f"transport: send-keys ({why})")
    pane, socket_name = view.pane_id or target.pane, target.socket_name
    line = f"/{facts.slash} {text}"
    # tmux reads a trailing semicolon of an argument as a command separator.
    typed = line[:-1] + "\\;" if line.endswith(";") else line
    code, _ = tmux(socket_name, "send-keys", "-t", pane, "-l", typed)
    if code != 0:
        return entry
    time.sleep(TYPE_SETTLE_SECONDS)
    # A question can open while the text is being typed; Enter would answer it.
    # The owner can also have typed in the meantime; Enter would submit that.
    settled = read_pane(pane, socket_name)
    if settled is None or not box_holds(settled.raw, line):
        return entry
    tmux(socket_name, "send-keys", "-t", pane, "Enter")
    needle = squash(text)[:MAX_FRAGMENT_CHARS]
    started = time.monotonic()
    pressed_again = False
    while time.monotonic() - started < KEYS_CONFIRM_SECONDS:
        time.sleep(KEYS_POLL_SECONDS)
        after = read_pane(pane, socket_name)
        state = input_box(after.raw) if after else "absent"
        if after and state == "empty" and needle in squash(after.screen):
            entry.state = "typed"
            record_send(facts, entry, "send-keys")
            break
        halfway = time.monotonic() - started >= KEYS_CONFIRM_SECONDS / 2
        stuck = after is not None and box_holds(after.raw, line)
        if stuck and halfway and not pressed_again:
            tmux(socket_name, "send-keys", "-t", pane, "Enter")
            pressed_again = True
    return entry


def cmd_send(args: argparse.Namespace) -> int:
    """Send one labelled message that opens with a slash command.

    RPC is used when every check passes. The pane is typed into only when
    `--pane` is given and RPC certainly delivered nothing.
    """
    text = compose(args.kind, read_body(args.text_file))
    pane, socket_name = args.pane, args.tmux_socket
    if pane is not None and not PANE_RE.match(pane):
        raise LeadError("not sent: that is not a tmux pane target")
    if socket_name and not SOCKET_RE.match(socket_name):
        raise LeadError("not sent: that is not a tmux socket name")
    ledger = str(Path(args.ledger).resolve())
    binding: Binding | None = None
    try:
        binding = load_binding(Path(args.ledger))
    except LeadError:
        if pane is None:
            raise
        why = "this ledger is not bound to a conversation"
    conversation = binding.conversation if binding else ""
    facts = SendFacts(ledger, conversation, args.kind, args.slash, args.when)
    digest = hashlib.sha256(text.encode()).hexdigest()
    if typed_unconfirmed(ledger, digest):
        raise LeadError("not sent: the same message was typed and is not confirmed yet")
    if binding is not None:
        if pane is not None and pane != binding.pane:
            raise LeadError(
                "not sent: --pane is not the pane this ledger was bound to",
                EXIT_BINDING,
            )
        socket_name = binding.tmux_socket
        try:
            return send_over_rpc(open_session(binding), facts, text)
        except NotSent as blocked:
            # agy lets go of the lock the moment its TUI leaves the conversation.
            if NO_LOCK_HOLDER in blocked.reason:
                raise LeadError(
                    f"not sent: {NO_LOCK_HOLDER}; the pane left the bound "
                    "conversation, bind again",
                    EXIT_BINDING,
                ) from None
            if pane is None:
                raise
            why = blocked.reason
        if any(entry.sha256 == digest for entry in binding.pending):
            raise LeadError("not sent: the same message is still queued or unconfirmed")
        pane = binding.target
    entry = send_over_keys(
        KeysTarget(str(pane), socket_name, binding), facts, text, why
    )
    if entry.state != "typed":
        raise LeadError(
            "typed, but the pane does not confirm it; do not retype, read the pane",
            EXIT_UNCERTAIN,
        )
    emit("typed")
    return EXIT_OK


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
    with contextlib.suppress(RpcError):
        reconcile_pending(session)
    emit(f"transport: rpc ({build})")
    emit(f"conversation: {binding.conversation[:8]} (pane {binding.pane})")
    emit(f"state: {run_state(session.summary)}")
    emit(f"steps: {steps if _valid_int(steps, 0, 2**31) else 'unknown'}")
    emit(f"waiting: {', '.join(waiting_kinds(session.summary)) or 'none'}")
    queued = sum(entry.state == "queued" for entry in binding.pending)
    emit(f"queued lead messages: {queued}")
    emit(f"unconfirmed lead messages: {len(binding.pending) - queued}")
    return EXIT_OK


def cmd_tail(args: argparse.Namespace) -> int:
    """Print the last steps of the bound conversation, one line per step."""
    session = open_session(load_binding(Path(args.ledger)))
    if session.client is None:
        raise LeadError(
            f"cannot read the conversation over RPC ({session.reason}); read the pane instead"
        )
    offset = (
        args.since if args.since is not None else max(0, session.step_count - args.max)
    )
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

    bind = commands.add_parser("bind", help="bind a ledger to agy's conversation")
    bind.add_argument("--ledger", required=True, help="the ledger file of the agy run")
    bind.add_argument("--conversation", required=True, help="agy's conversation id")
    bind.add_argument("--pane", required=True, help="tmux target of agy's pane")
    bind.add_argument("--tmux-socket", default="", help="tmux socket name (tmux -L)")
    bind.set_defaults(run=cmd_bind)

    send = commands.add_parser("send", help="send one labelled message to agy")
    send.add_argument("--ledger", required=True, help=ledger_help)
    send.add_argument("--kind", required=True, choices=sorted(KIND_LABELS))
    send.add_argument("--slash", required=True, choices=SLASH_COMMANDS)
    send.add_argument(
        "--when",
        choices=sorted(DELIVERY),
        default="idle",
        help="idle: after the running turn (default); next: at agy's next step",
    )
    send.add_argument("--text-file", required=True, help='message body; "-" is stdin')
    send.add_argument(
        "--pane",
        help="agy's pane; allows typing the message there when RPC delivered nothing",
    )
    send.add_argument(
        "--tmux-socket", default="", help="tmux socket for an unbound send"
    )
    send.set_defaults(run=cmd_send)

    watch = commands.add_parser("watch", help="one line per event; silent otherwise")
    watch.add_argument("--ledger", required=True, help="the ledger file of the agy run")
    watch.add_argument("--repo", required=True, help="repository whose origin is read")
    watch.add_argument("--pane", required=True, help="tmux target of agy's pane")
    watch.add_argument("--tmux-socket", default="", help="tmux socket name (tmux -L)")
    watch.add_argument("--once", action="store_true", help="exit after the first event")
    watch.set_defaults(run=cmd_watch)

    selftest = commands.add_parser(
        "selftest", help="check the running agy build before RPC is used with it"
    )
    selftest.add_argument("--yes", action="store_true", help="agree to the model calls")
    selftest.add_argument(
        "--model", default=SELFTEST_MODEL, help=f"model ({SELFTEST_MODEL})"
    )
    selftest.set_defaults(run=cmd_selftest)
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
