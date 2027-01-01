"""Decide what repeated runs of one test say about a pull request."""

from collections.abc import Sequence
from enum import Enum

from sandbox.results import Status

RUNS_PER_VERSION = 3


class Verdict(Enum):
    CHANGED = "changed"
    SAME = "same"
    FLAKY = "flaky"
    INVALID = "invalid"


def decide(old: Sequence[Status], new: Sequence[Status]) -> Verdict:
    """Compare one test's runs on the old code with its runs on the new code."""

    # A caller's mistake, not evidence: as Invalid, it would hide real regressions.
    for status in (*old, *new):
        if not isinstance(status, Status):
            raise TypeError(f"expected Status values, got {status!r:.80}")

    # 1. Too few or too many runs: the evidence is incomplete.
    if len(old) != RUNS_PER_VERSION or len(new) != RUNS_PER_VERSION:
        return Verdict.INVALID

    # 2. An error or timeout means the test never gave a real answer.
    if any(status not in (Status.PASS, Status.FAIL) for status in (*old, *new)):
        return Verdict.INVALID

    # 3. The same code gave different answers, so the test cannot be trusted.
    if len(set(old)) > 1 or len(set(new)) > 1:
        return Verdict.FLAKY

    # 4. The test never passed on the old code, so it never described it.
    if old[0] is Status.FAIL:
        return Verdict.INVALID

    # 5. The old code always passed, so the new code decides.
    return Verdict.CHANGED if new[0] is Status.FAIL else Verdict.SAME
