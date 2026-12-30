"""Records of repeated runs of one test on two versions of a project.

This module records what happened. It gives no verdict: comparing the outcomes is the user's
HAND part (milestone 1, session 6). Status uses the names from the spec (p.3), so that the
verdict function can take VersionRecord.statuses directly.
"""

from __future__ import annotations

import enum
import hashlib
import inspect
import json
import re
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Dict, List, Mapping, Optional, Tuple

from sandbox.runner import Outcome, SandboxResult

RECORD_FORMAT = "diffwitness-paired-runs/1"
RUNS_PER_VERSION = 3
OUTPUT_TAIL = 4000
CUT = "[...]"  # marks output whose beginning was dropped
MARKER = "DIFFWITNESS-REPORT"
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
    return text if len(text) <= OUTPUT_TAIL else CUT + text[-OUTPUT_TAIL:]


def _report(stdout: bytes, token: str) -> Tuple[Optional[Dict[str, Any]], str]:
    marker = f"{MARKER} {token} "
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
    """Classify a complete report.

    FAIL is evidence for a verdict, so it needs a clean run: exactly one test, every phase
    reported, and nothing wrong except the assertion. If the teardown also broke, the run is an
    ERROR, and its detail keeps the assertion message.
    """
    collected, phases = report["collected"], report["phases"]
    if len(collected) != 1:
        return Status.ERROR, f"expected exactly one test, pytest collected {len(collected)}"
    asserted, timed_out, errors = "", "", []
    for phase in phases:
        if phase["outcome"] == "passed":
            continue
        problem = f"{phase.get('exception', 'no exception')}: {phase.get('message', '')}".strip()
        if phase["outcome"] == "skipped":
            errors.append(f"the test did not run to an answer ({problem})")
        elif phase["when"] != "call" or phase.get("assertion") is not True:
            errors.append(f"{phase['when']} raised {problem}")
        elif str(phase.get("message", "")).startswith("Timeout >"):  # pytest-timeout
            timed_out = problem
        else:
            asserted = problem
    if not errors and [phase["when"] for phase in phases] != ["setup", "call", "teardown"]:
        errors.append("the test did not complete all its phases")
    expected_exit = 1 if asserted or timed_out else 0
    if not errors and report["exit"] != expected_exit:
        errors.append(f"pytest exited with {report['exit']}, expected {expected_exit}")
    if errors:
        if asserted or timed_out:
            errors.append(f"the test itself reported {asserted or timed_out}")
        return Status.ERROR, "; ".join(errors)
    if timed_out:
        return Status.TIMEOUT, timed_out
    return (Status.FAIL, asserted) if asserted else (Status.PASS, "")


def _classify(
    outcome: Outcome, exit_code: Optional[int], stdout: bytes, token: str
) -> Tuple[Status, str, Optional[float]]:
    """Status, detail and test time of one run. Anything unclear is an ERROR, never a pass."""
    if outcome is Outcome.TIMEOUT:
        return Status.TIMEOUT, "stopped at the sandbox time limit", None
    if outcome is not Outcome.EXITED:
        return Status.ERROR, f"stopped by the sandbox: {outcome.value}", None
    report, problem = _report(stdout, token)
    if report is None:
        return Status.ERROR, f"{problem} (exit code {exit_code})", None
    status, detail = _judge(report)
    times = [phase.get("seconds") for phase in report["phases"] if phase["when"] == "call"]
    seconds = round(float(times[0]), 4) if times and times[0] is not None else None
    return status, detail, seconds


def classification_sha256() -> str:
    """Identifies the current classification rules: the source of the three functions above.

    A changed comment counts as a change too. That is harmless, because saved results are then
    reclassified from their saved output, not run again.
    """
    rules = "\n".join(inspect.getsource(rule) for rule in (_report, _judge, _classify))
    return hashlib.sha256(rules.encode()).hexdigest()


def read_run(number: int, result: SandboxResult, token: str) -> TestRun:
    """Turn one sandbox result into a recorded run."""
    status, detail, test_seconds = _classify(
        result.outcome, result.exit_code, result.stdout, token)
    return TestRun(number, status, detail, round(result.seconds, 3), test_seconds,
                   result.exit_code, _tail(result.stdout), _tail(result.stderr))


def _reclassify_run(run: TestRun) -> Optional[TestRun]:
    """Classify a saved run again, or return None if its saved output is not enough.

    The token is not saved on its own, so it is read from the report line. That is safe only
    when the output holds a single token, and when cut output is known to have held one valid
    report, which is what a recorded test time shows.
    """
    if run.exit_code is None:  # stopped by the sandbox; which limit it hit is not saved
        return None
    tokens = {line.split(" ")[1] for line in run.stdout.splitlines() if line.startswith(f"{MARKER} ")}
    cut = run.stdout.startswith(CUT)
    if len(tokens) > 1 or (cut and (not tokens or run.test_seconds is None)):
        return None
    status, detail, test_seconds = _classify(
        Outcome.EXITED, run.exit_code, run.stdout.encode(), tokens.pop() if tokens else "none")
    return replace(run, status=status, detail=detail, test_seconds=test_seconds)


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



def reclassify(record: PairedRecord) -> Optional[PairedRecord]:
    """Apply the current classification rules to a saved record, without running anything.

    Only status, detail and test time can change. Returns None if any run cannot be classified
    from its saved output; that PR must then be run again.
    """
    sides = []
    for version in (record.before, record.after):
        runs = [run for run in map(_reclassify_run, version.runs) if run is not None]
        if len(runs) != len(version.runs):
            return None
        sides.append(replace(version, runs=runs))
    return replace(record, before=sides[0], after=sides[1])
