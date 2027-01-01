"""Paid model calls: a hard spending cap, a reply cache and a log of every call (DECISIONS.md D36).

The order of writes is what makes the cap safe. A call is logged with the most it could cost
before it is sent, and with its real cost when it ends. If the program dies in between, the call
keeps counting at its full possible cost. The reply is saved before the call is marked as ended,
so a reply that was paid for is never asked for again.
"""

from __future__ import annotations

import datetime
import fcntl
import hashlib
import json
import os
import threading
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

MAX_RETRIES = 2  # by the SDK, for rate limits and server errors
_TIMEOUT_SECONDS = 600.0
_OVERHEAD_TOKENS = 2000  # for what the service adds around a request, such as the output format
LOG_NAME, REPLIES, LOCK_NAME = "log.jsonl", "replies", "lock"


class SpendingCapReached(Exception):
    """The next call could pass the cap. Nothing was sent, and earlier replies are saved."""


class ModelCallError(Exception):
    """A call failed after the SDK's own retries."""


class CallLogError(Exception):
    """The call log is damaged or in use, so the money already spent is not known."""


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
    hour = written - five_minutes  # anything unexplained counts at the higher price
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
    """An upper limit, before sending: a token is never shorter than one byte.

    It covers every attempt the SDK may make, because one that timed out may still be billed.
    """
    tokens = len(json.dumps(request, ensure_ascii=False).encode()) + _OVERHEAD_TOKENS
    once = cost_rupees({"input_tokens": tokens, "output_tokens": request["max_tokens"]})
    return once * (1 + MAX_RETRIES)


def _sha256(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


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
        self._ended = 0.0
        self._next = 0
        self._log: Any = None
        self._process_lock: Any = None

    def __enter__(self) -> ModelClient:
        if self._api is None:
            self._api = anthropic.Anthropic(max_retries=MAX_RETRIES, timeout=_TIMEOUT_SECONDS)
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
                    self._open[number] = float(entry["most_rupees"])
                elif entry["event"] == "end":
                    del self._open[number]
                    self._ended += float(entry["rupees"])
                else:
                    raise ValueError(f"unknown event {entry['event']!r}")
                self._next = max(self._next, number + 1)
        except (ValueError, KeyError, TypeError) as error:
            raise CallLogError(f"cannot read {path}: {error!r}") from error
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

    def ask(self, system: str, user: str, schema: Mapping[str, Any], run: int, label: str,
            max_tokens: int = 16000, effort: str = "medium") -> Reply:
        """Send one prompt and return the reply, or the saved one for the same request and run.

        label only describes the call in the log. It is never sent to the model.
        """
        request = build_request(system, user, schema, max_tokens, effort)
        sha256 = _sha256(request)
        path = self._folder / REPLIES / f"{sha256}-{run}.json"
        if path.exists():
            saved = json.loads(path.read_text("utf-8"))
            return Reply(saved["text"], saved["stop_reason"], saved["usage"], saved["rupees"],
                         sha256, True)
        number = self._start(request, run, label, sha256)
        try:
            raw = self._api.messages.with_raw_response.create(**request)
            message = raw.parse()
        except anthropic.APIStatusError as error:  # an error answer is not billed
            self._end(number, 0.0, error=f"{type(error).__name__} {error.status_code}")
            raise ModelCallError(f"{type(error).__name__}: {error}") from error
        except anthropic.AnthropicError as error:  # the answer was lost, and may have been billed
            self._end(number, self._open[number], error=type(error).__name__)
            raise ModelCallError(f"{type(error).__name__}: {error}") from error
        usage = message.usage.to_dict()
        attempts = 1 + int(raw.http_request.headers.get("x-stainless-retry-count", 0))
        reply = Reply("".join(block.text for block in message.content if block.type == "text"),
                      str(message.stop_reason), usage, cost_rupees(usage) * attempts, sha256, False)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({
            "request_sha256": sha256, "run": run, "model": message.model, "message_id": message.id,
            "stop_reason": reply.stop_reason, "text": reply.text, "usage": usage,
            "attempts": attempts, "rupees": round(reply.rupees, 6),
        }, indent=2) + "\n", "utf-8")
        os.replace(temporary, path)
        self._end(number, reply.rupees, attempts=attempts, usage={
            name: usage.get(name) for name in (
                "input_tokens", "output_tokens", "cache_read_input_tokens",
                "cache_creation_input_tokens")}, stop_reason=reply.stop_reason)
        return reply
