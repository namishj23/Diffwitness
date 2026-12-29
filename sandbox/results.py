"""Records of repeated runs of one test on two versions of a project.

This module records what happened. It gives no verdict: comparing the outcomes is the user's
HAND part (milestone 1, session 6). Status uses the names from the spec (p.3), so that the
verdict function can take VersionRecord.statuses directly.
"""

from __future__ import annotations

import enum
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Tuple

from sandbox.runner import Outcome, SandboxResult

RECORD_FORMAT = "diffwitness-paired-runs/1"
RUNS_PER_VERSION = 3
OUTPUT_TAIL = 4000
BEFORE, AFTER = "before", "after"
_COMMIT = re.compile(r"^[0-9a-f]{40}$")


class RecordError(Exception):
    """A record is missing, malformed, or does not belong with the other one."""


class Status(enum.Enum):
    """The outcome of one run of one test."""

    PASS = "pass"
    FAIL = "fail"  # an assertion in the test did not hold
    ERROR = "error"  # import, setup, crash or environment problem
    TIMEOUT = "timeout"


@dataclass(frozen=True)
class TestRun:
    """One run. seconds covers the whole container; test_seconds only the test function."""

    __test__ = False  # not a pytest class

    number: int
    status: Status
    detail: str
    seconds: float
    test_seconds: Optional[float]
    exit_code: Optional[int]
    stdout: str
    stderr: str


def _tail(output: bytes) -> str:
    text = output.decode("utf-8", "replace")
    return text if len(text) <= OUTPUT_TAIL else "[...]" + text[-OUTPUT_TAIL:]


def _report(stdout: bytes, token: str) -> Tuple[Optional[Dict[str, Any]], str]:
    marker = f"DIFFWITNESS-REPORT {token} "
    lines = [x for x in stdout.decode("utf-8", "replace").splitlines() if x.startswith(marker)]
    if len(lines) != 1:
        return None, f"expected one report from the test process, found {len(lines)}"
    try:
        report = json.loads(lines[0][len(marker):])
        [str(phase["when"]) + str(phase["outcome"]) for phase in report["phases"]]
        int(report["exit"]), list(report["collected"])
    except (ValueError, KeyError, TypeError):
        return None, "the report from the test process is malformed"
    return report, ""


def _judge(report: Mapping[str, Any]) -> Tuple[Status, str]:
    collected, phases = report["collected"], report["phases"]
    if len(collected) != 1:
        return Status.ERROR, f"expected exactly one test, pytest collected {len(collected)}"
    for phase in phases:
        if phase["outcome"] == "passed":
            continue
        problem = f"{phase.get('exception', 'no exception')}: {phase.get('message', '')}".strip()
        if phase["outcome"] == "skipped":
            return Status.ERROR, f"the test did not run to an answer ({problem})"
        if phase["when"] == "call" and phase.get("assertion") is True:
            if str(phase.get("message", "")).startswith("Timeout >"):  # pytest-timeout
                return Status.TIMEOUT, problem
            return Status.FAIL, problem
        return Status.ERROR, f"{phase['when']} raised {problem}"
    if [phase["when"] for phase in phases] != ["setup", "call", "teardown"]:
        return Status.ERROR, "the test did not complete all its phases"
    if report["exit"] != 0:
        return Status.ERROR, f"the test passed but pytest exited with {report['exit']}"
    return Status.PASS, ""


def read_run(number: int, result: SandboxResult, token: str) -> TestRun:
    """Turn one sandbox result into a recorded run. Anything unclear is an ERROR, never a pass."""
    test_seconds: Optional[float] = None
    if result.outcome is Outcome.TIMEOUT:
        status, detail = Status.TIMEOUT, "stopped at the sandbox time limit"
    elif result.outcome is not Outcome.EXITED:
        status, detail = Status.ERROR, f"stopped by the sandbox: {result.outcome.value}"
    else:
        report, problem = _report(result.stdout, token)
        if report is None:
            status, detail = Status.ERROR, f"{problem} (exit code {result.exit_code})"
        else:
            status, detail = _judge(report)
            times = [p.get("seconds") for p in report["phases"] if p["when"] == "call"]
            test_seconds = round(float(times[0]), 4) if times and times[0] is not None else None
    return TestRun(number, status, detail, round(result.seconds, 3), test_seconds,
                   result.exit_code, _tail(result.stdout), _tail(result.stderr))


@dataclass(frozen=True)
class VersionRecord:
    """Every run of one test on one version, with the conditions it ran under."""

    side: str
    pr: str
    test_id: str
    test_sha256: str
    commit: str
    image: str
    build_seconds: float
    conditions: Dict[str, str]  # platform, Python and limits
    packages: List[str]  # installed, as name==version
    declared_packages: List[str]  # what this version's own requirements resolve to
    runs: List[TestRun] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.side not in (BEFORE, AFTER):
            raise RecordError(f"side must be before or after, got {self.side!r}")
        if _COMMIT.match(self.commit) is None:
            raise RecordError(f"not a full commit ID: {self.commit!r}")
        numbers = [run.number for run in self.runs]
        if numbers != list(range(1, RUNS_PER_VERSION + 1)):
            raise RecordError(
                f"{self.side} needs runs 1 to {RUNS_PER_VERSION} in order, got {numbers}"
            )

    @property
    def statuses(self) -> List[Status]:
        """The outcomes in run order."""
        return [run.status for run in self.runs]


@dataclass(frozen=True)
class PairedRecord:
    """The same test on both versions of one PR. Refuses records that do not belong together."""

    before: VersionRecord
    after: VersionRecord
    environment_build_seconds: float

    def __post_init__(self) -> None:
        if (self.before.side, self.after.side) != (BEFORE, AFTER):
            raise RecordError("a pair needs one before and one after record, in that order")
        for name in ("pr", "test_id", "test_sha256"):
            old, new = getattr(self.before, name), getattr(self.after, name)
            if old != new:
                raise RecordError(f"records differ in {name}: {old!r} and {new!r}")
        if self.before.commit == self.after.commit:
            raise RecordError("before and after are the same commit")

    def differences(self) -> Dict[str, List[str]]:
        """What differed between the versions, other than the code itself."""
        old, new = self.before, self.after
        keys = sorted(set(old.conditions) | set(new.conditions))

        def changed(a: List[str], b: List[str]) -> List[str]:
            return [f"- {x}" for x in sorted(set(a) - set(b))] + [
                f"+ {x}" for x in sorted(set(b) - set(a))]
        return {
            "conditions": [f"{k}: {old.conditions.get(k)} -> {new.conditions.get(k)}"
                           for k in keys if old.conditions.get(k) != new.conditions.get(k)],
            "installed_packages": changed(old.packages, new.packages),
            "declared_packages": changed(old.declared_packages, new.declared_packages),
        }

    def to_json(self) -> str:
        document = {
            "format": RECORD_FORMAT,
            "environment_build_seconds": self.environment_build_seconds,
            "differences": self.differences(),
            BEFORE: asdict(self.before),
            AFTER: asdict(self.after),
        }
        return json.dumps(document, indent=2, default=lambda value: value.value) + "\n"

    @classmethod
    def from_json(cls, text: str) -> PairedRecord:
        try:
            document = json.loads(text)
            if document["format"] != RECORD_FORMAT:
                raise RecordError(f"unknown record format: {document['format']!r}")
            sides = []
            for side in (BEFORE, AFTER):
                data = dict(document[side])
                data["runs"] = [
                    TestRun(**{**run, "status": Status(run["status"])}) for run in data["runs"]
                ]
                sides.append(VersionRecord(**data))
            return cls(sides[0], sides[1], float(document["environment_build_seconds"]))
        except (ValueError, KeyError, TypeError) as error:
            raise RecordError(f"malformed paired record: {error!r}") from error
