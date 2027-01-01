"""Paid model calls: a hard spending cap, a reply cache and a log of every call (DECISIONS.md D36).

The order of writes is what makes the cap safe. A call is logged with the most it could cost
before it is sent, and with its real cost when it ends. If the program dies in between, the call
keeps counting at its full possible cost. The reply is saved before the call is marked as ended,
so a reply that was paid for is never asked for again.

Retries are made here and not by the SDK, because a lost answer may still be billed. Every attempt
is a call of its own, with its own place under the cap.
"""

from __future__ import annotations

import datetime
import fcntl
import hashlib
import json
import math
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping

import anthropic

MODEL = "claude-haiku-5-5"
CAP_RUPEES = 2000.0  # for the whole project; the user's limit (Roadmap v2 p.3)
RUPEES_PER_DOLLAR = 100.0  # rounded up on purpose, so the cap stops early rather than late

# Dollars per million tokens, read on 2027-01-01. One long prompt makes the whole request cost more.
LONG_PROMPT_TOKENS = 100_000
SHORT_PRICES = (0.10, 0.50)  # input, output
LONG_PRICES = (0.50, 2.50)
CACHE_READ, CACHE_WRITE_5M, CACHE_WRITE_1H = 0.1, 1.25, 2.0  # times the input price

ATTEMPTS = 5
_TIMEOUT_SECONDS = 600.0
_LONGEST_WAIT = 60.0  # seconds between attempts
_NOT_ACCEPTED = (429, 529)  # rate limit, overloaded: turned away unread, so free, and worth a retry
_OVERHEAD_TOKENS = 2000  # for what the service adds around a request, such as the output format
LOG_NAME, REPLIES, LOCK_NAME = "log.jsonl", "replies", "lock"


class SpendingCapReached(Exception):
    """The next call could pass the cap. Nothing was sent, and earlier replies are saved."""


class ModelCallError(Exception):
    """A call failed for good, or after every attempt."""


class CallLogError(Exception):
    """The saved calls are damaged or in use, so the money already spent is not known."""


@dataclass(frozen=True)
class Reply:
    """One model reply. text is empty if the model wrote none."""

    text: str
    stop_reason: str
    usage: Dict[str, Any]
    rupees: float
    request_sha256: str
    from_cache: bool


def cost_rupees(usage: Mapping[str, Any]) -> float:
    """The price of one finished call, from the token counts the service reported."""
    plain = usage.get("input_tokens") or 0
    read = usage.get("cache_read_input_tokens") or 0
    written = usage.get("cache_creation_input_tokens") or 0
    five_minutes = (usage.get("cache_creation") or {}).get("ephemeral_5m_input_tokens") or 0
    hour = max(0, written - five_minutes)  # anything unexplained counts at the higher price
    long = plain + read + written > LONG_PROMPT_TOKENS
    price_in, price_out = LONG_PRICES if long else SHORT_PRICES
    weighted = plain + CACHE_READ * read + CACHE_WRITE_5M * five_minutes + CACHE_WRITE_1H * hour
    dollars = (weighted * price_in + (usage.get("output_tokens") or 0) * price_out) / 1e6
    return dollars * RUPEES_PER_DOLLAR


def build_request(system: str, user: str, schema: Mapping[str, Any], max_tokens: int = 16000,
                  effort: str = "medium") -> Dict[str, Any]:
    """Everything that is sent for one prompt."""
    return {
        "model": MODEL, "max_tokens": max_tokens, "system": system,
        "messages": [{"role": "user", "content": user}],
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    }


def most_it_could_cost(request: Mapping[str, Any]) -> float:
    """An upper limit for one attempt, before sending: a token is never shorter than one byte."""
    tokens = len(json.dumps(request, ensure_ascii=False).encode()) + _OVERHEAD_TOKENS
    return cost_rupees({"input_tokens": tokens, "output_tokens": request["max_tokens"]})


def _amount(value: Any) -> float:
    """A cost from a saved file. Anything that could switch the cap off is refused."""
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"not a cost: {value!r}")
    return float(value)


def _wait(error: anthropic.APIStatusError, attempt: int) -> float:
    """Seconds until the next attempt: what the service asked for, or 1, 2, 4, 8."""
    try:
        asked = float(error.response.headers.get("retry-after", ""))
    except ValueError:
        asked = 2.0 ** attempt
    return min(max(asked, 0.0), _LONGEST_WAIT)


class ModelClient:
    """Use as a context manager. Only one process at a time may use a folder."""

    def __init__(self, folder: Path, api: Any = None, cap_rupees: float = CAP_RUPEES) -> None:
        if not 0 < cap_rupees <= CAP_RUPEES:
            raise ValueError(f"the cap can be lowered but not raised above {CAP_RUPEES} rupees")
        self.cap_rupees = cap_rupees
        self._folder = folder
        self._api = api
        self._lock = threading.Lock()
        self._open: Dict[int, float] = {}  # calls without an end, at their full possible cost
        self._asking: Dict[Path, threading.Lock] = {}  # one caller at a time for each reply
        self._ended = 0.0
        self._next = 0
        self._log: Any = None
        self._process_lock: Any = None

    def __enter__(self) -> ModelClient:
        if self._api is None:
            self._api = anthropic.Anthropic(max_retries=0, timeout=_TIMEOUT_SECONDS)
            if not (self._api.api_key or self._api.auth_token or self._api.credentials):
                raise ModelCallError("no Anthropic credentials found; set ANTHROPIC_API_KEY")
        (self._folder / REPLIES).mkdir(parents=True, exist_ok=True)
        self._process_lock = open(self._folder / LOCK_NAME, "w")
        try:
            fcntl.flock(self._process_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self._process_lock.close()
            raise CallLogError(f"another process is making calls in {self._folder}") from None
        try:
            self._read_log()
        except BaseException:
            self._process_lock.close()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        self._log.close()
        self._process_lock.close()

    @property
    def spent_rupees(self) -> float:
        """Everything spent so far, with unfinished calls at their full possible cost."""
        return self._ended + sum(self._open.values())

    def _read_log(self) -> None:
        path = self._folder / LOG_NAME
        content = path.read_bytes() if path.exists() else b""
        whole = content[:content.rfind(b"\n") + 1]  # a crash can cut the last line short
        try:
            for line in whole.decode().splitlines():
                entry = json.loads(line)
                number = int(entry["call"])
                if entry["event"] == "start":
                    self._open[number] = _amount(entry["most_rupees"])
                elif entry["event"] == "end":
                    del self._open[number]
                    self._ended += _amount(entry["rupees"])
                else:
                    raise ValueError(f"unknown event {entry['event']!r}")
                self._next = max(self._next, number + 1)
            replies = sum(_amount(json.loads(reply.read_text("utf-8"))["rupees"])
                          for reply in (self._folder / REPLIES).glob("*.json"))
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise CallLogError(f"cannot read the saved calls in {self._folder}: {error!r}") from error
        if replies > self.spent_rupees + 0.01:  # a lost or older log must not lower the total
            raise CallLogError(f"the saved replies cost {replies:.2f} rupees, but {path} accounts "
                               f"for only {self.spent_rupees:.2f}; restore the log")
        self._log = open(path, "ab")
        self._log.truncate(len(whole))

    def _write_log(self, entry: Mapping[str, Any]) -> None:
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._log.write(json.dumps({**entry, "at": now}).encode() + b"\n")
        self._log.flush()
        os.fsync(self._log.fileno())

    def _start(self, request: Mapping[str, Any], run: int, label: str, sha256: str) -> int:
        most = most_it_could_cost(request)
        with self._lock:
            if self.spent_rupees + most > self.cap_rupees:
                raise SpendingCapReached(
                    f"{self.spent_rupees:.2f} of {self.cap_rupees:.0f} rupees are spent, and the "
                    f"next call could cost {most:.2f}")
            number, self._next = self._next, self._next + 1
            self._write_log({"event": "start", "call": number, "label": label, "run": run,
                             "request_sha256": sha256, "model": request["model"],
                             "most_rupees": round(most, 6)})
            self._open[number] = most
        return number

    def _end(self, number: int, rupees: float, **details: Any) -> None:
        with self._lock:
            self._write_log({"event": "end", "call": number, "rupees": round(rupees, 6), **details})
            del self._open[number]
            self._ended += rupees

    def _attempt(self, request: Mapping[str, Any], run: int, label: str, sha256: str) -> Any:
        """Send once. Returns the message and its call number, which is still open."""
        number = self._start(request, run, label, sha256)
        try:
            message = self._api.messages.create(**request)
            if message.usage is None or message.content is None:
                raise anthropic.AnthropicError("the reply has no usage or no content")
        except anthropic.APIStatusError as error:
            # A 4xx request was turned away. After any other server error, nobody knows.
            free = error.status_code < 500 or error.status_code in _NOT_ACCEPTED
            self._end(number, 0.0 if free else self._open[number],
                      error=f"{type(error).__name__} {error.status_code}")
            raise
        except anthropic.AnthropicError as error:  # the answer was lost, and may have been billed
            self._end(number, self._open[number], error=type(error).__name__)
            raise
        return message, number

    def _send(self, request: Mapping[str, Any], run: int, label: str, sha256: str) -> Any:
        """Send until there is a reply, the error is final, or the attempts are used up."""
        for attempt in range(ATTEMPTS):
            last = attempt == ATTEMPTS - 1
            try:
                return self._attempt(request, run, label, sha256)
            except anthropic.APIStatusError as error:
                if last or (error.status_code < 500 and error.status_code not in _NOT_ACCEPTED):
                    raise ModelCallError(f"{type(error).__name__}: {error}") from error
                time.sleep(_wait(error, attempt))
            except anthropic.AnthropicError as error:
                if last or not isinstance(error, anthropic.APIConnectionError):
                    raise ModelCallError(f"{type(error).__name__}: {error}") from error
                time.sleep(2.0 ** attempt)
        raise AssertionError("unreachable")

    def _saved(self, path: Path, sha256: str, run: int) -> Reply:
        try:
            saved = json.loads(path.read_text("utf-8"))
            if (saved["request_sha256"], saved["run"]) != (sha256, run):
                raise ValueError("it answers another request")
            return Reply(saved["text"], saved["stop_reason"], saved["usage"],
                         _amount(saved["rupees"]), sha256, True)
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise CallLogError(f"the saved reply {path} is damaged: {error!r}") from error

    def ask(self, system: str, user: str, schema: Mapping[str, Any], run: int, label: str,
            max_tokens: int = 16000, effort: str = "medium") -> Reply:
        """Send one prompt and return the reply, or the saved one for the same request and run.

        label only describes the call in the log. It is never sent to the model.
        """
        request = build_request(system, user, schema, max_tokens, effort)
        # Not sorted: the order of a schema's properties is the order the model writes them in.
        sha256 = hashlib.sha256(json.dumps(request).encode()).hexdigest()
        path = self._folder / REPLIES / f"{sha256}-{run}.json"
        with self._lock:
            one_at_a_time = self._asking.setdefault(path, threading.Lock())
        with one_at_a_time:
            if path.exists():
                return self._saved(path, sha256, run)
            message, number = self._send(request, run, label, sha256)
            usage = message.usage.to_dict()
            reply = Reply("".join(block.text for block in message.content if block.type == "text"),
                          str(message.stop_reason), usage, cost_rupees(usage), sha256, False)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps({
                "request_sha256": sha256, "run": run, "call": number, "model": message.model,
                "message_id": message.id, "stop_reason": reply.stop_reason, "text": reply.text,
                "usage": usage, "rupees": round(reply.rupees, 6),
            }, indent=2) + "\n", "utf-8")
            os.replace(temporary, path)
            self._end(number, reply.rupees, stop_reason=reply.stop_reason, usage={
                name: usage.get(name) for name in (
                    "input_tokens", "output_tokens", "cache_read_input_tokens",
                    "cache_creation_input_tokens")})
            return reply
