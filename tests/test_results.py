"""Result collection and pairing, using synthetic sandbox results. No Docker."""

from __future__ import annotations

import dataclasses
import json
import unittest
from typing import Any, Dict, List

from sandbox.results import (
    AFTER, BEFORE, OUTPUT_TAIL, PairedRecord, RecordError, Status, TestRun, VersionRecord, read_run,
    reclassify,
)
from sandbox.runner import Outcome, SandboxResult

TOKEN = "t0ken"


def phase(when: str, outcome: str = "passed", **extra: Any) -> Dict[str, Any]:
    return {"when": when, "outcome": outcome, "seconds": 0.5, **extra}


GOOD = [phase("setup"), phase("call"), phase("teardown")]
RAISED = {"outcome": "failed", "exception": "ValueError", "message": "boom", "assertion": False}
ASSERTED = {**RAISED, "exception": "AssertionError", "assertion": True}


def report(phases: List[Dict[str, Any]], exit_code: int = 0, collected: int = 1,
           token: str = TOKEN) -> bytes:
    body = {"collected": ["t.py::t"] * collected, "phases": phases, "exit": exit_code}
    return f"pytest text\nDIFFWITNESS-REPORT {token} {json.dumps(body)}\n".encode()


def exited(stdout: bytes, code: int = 0) -> SandboxResult:
    return SandboxResult(Outcome.EXITED, code, stdout, b"", 1.25)


def status(stdout: bytes, code: int = 0) -> Status:
    return read_run(1, exited(stdout, code), TOKEN).status


class ReadRunTest(unittest.TestCase):
    def test_pass(self) -> None:
        run = read_run(2, exited(report(GOOD)), TOKEN)
        self.assertEqual((run.number, run.status, run.detail), (2, Status.PASS, ""))
        self.assertEqual((run.seconds, run.test_seconds, run.exit_code), (1.25, 0.5, 0))

    def test_assertion_failure(self) -> None:
        run = read_run(1, exited(report([GOOD[0], phase("call", **ASSERTED), GOOD[2]], 1)), TOKEN)
        self.assertEqual((run.status, run.detail), (Status.FAIL, "AssertionError: boom"))

    def test_execution_errors(self) -> None:
        cases = {
            "exception in the test": report([GOOD[0], phase("call", **RAISED), GOOD[2]], 1),
            "exception in setup": report([phase("setup", **RAISED), GOOD[2]], 1),
            "assertion in setup": report([phase("setup", **ASSERTED), GOOD[2]], 1),
            "exception in teardown": report([GOOD[0], GOOD[1], phase("teardown", **RAISED)], 1),
            "skipped": report([phase("setup", "skipped"), GOOD[2]]),
            "nothing collected": report([], 4, collected=0),
            "two tests collected": report(GOOD, collected=2),
            "phase missing": report(GOOD[:2]),
            "pytest disagrees": report(GOOD, 1),
        }
        for name, stdout in cases.items():
            with self.subTest(name):
                self.assertEqual(status(stdout), Status.ERROR)

    def test_assertion_failure_with_a_teardown_error_is_an_error(self) -> None:
        broken = phase("teardown", **{**RAISED, "message": "cleanup broke"})
        run = read_run(1, exited(report([GOOD[0], phase("call", **ASSERTED), broken], 1)), TOKEN)
        self.assertEqual(run.status, Status.ERROR)
        self.assertIn("cleanup broke", run.detail)
        self.assertIn("AssertionError: boom", run.detail)  # the assertion is not lost

    def test_assertion_failure_needs_a_complete_and_consistent_report(self) -> None:
        failed = phase("call", **ASSERTED)
        cases = {"no teardown": report([GOOD[0], failed], 1),
                 "pytest says passed": report([GOOD[0], failed, GOOD[2]], 0),
                 "pytest was interrupted": report([GOOD[0], failed, GOOD[2]], 2)}
        for name, stdout in cases.items():
            with self.subTest(name):
                self.assertEqual(status(stdout), Status.ERROR)

    def test_timeouts(self) -> None:
        stopped = SandboxResult(Outcome.TIMEOUT, None, report(GOOD), b"", 60.0)
        self.assertEqual(read_run(1, stopped, TOKEN).status, Status.TIMEOUT)
        plugin = phase("call", **{**ASSERTED, "exception": "Failed", "message": "Timeout >5.0s"})
        self.assertEqual(status(report([GOOD[0], plugin, GOOD[2]], 1)), Status.TIMEOUT)

    def test_runs_stopped_by_other_limits_are_errors_even_with_a_good_report(self) -> None:
        for outcome in (Outcome.OUTPUT_LIMIT, Outcome.OUT_OF_MEMORY):
            result = SandboxResult(outcome, None, report(GOOD), b"", 1.0)
            self.assertEqual(read_run(1, result, TOKEN).status, Status.ERROR)

    def test_missing_malformed_or_forged_reports_are_errors(self) -> None:
        marker = f"DIFFWITNESS-REPORT {TOKEN} ".encode()
        cases = {
            "no output": b"",
            "no report": b"1 passed\n",
            "wrong token": report(GOOD, token="other"),
            "two reports": report(GOOD) + report(GOOD),
            "broken JSON": marker + b"{oops\n",
            "not an object": marker + b"[]\n",
            "missing keys": marker + b'{"phases": []}\n',
            "bad phases": marker + b'{"phases": [1], "exit": 0, "collected": []}\n',
        }
        for name, stdout in cases.items():
            with self.subTest(name):
                self.assertEqual(status(stdout), Status.ERROR)

    def test_long_output_keeps_the_end(self) -> None:
        run = read_run(1, exited(b"a" * 9000 + b"END"), TOKEN)
        self.assertEqual(len(run.stdout), OUTPUT_TAIL + len("[...]"))
        self.assertTrue(run.stdout.endswith("END"))


def make_run(number: int, outcome: Status = Status.PASS) -> TestRun:
    return TestRun(number, outcome, "", float(number), 0.1, 0, f"out {number}", "")


def version(side: str, **changes: Any) -> VersionRecord:
    values: Dict[str, Any] = {
        "side": side, "pr": "https://github.com/a/b/pull/1", "test_id": "t.py::t",
        "test_sha256": "f" * 64, "commit": ("a" if side == BEFORE else "b") * 40, "image": "i",
        "build_seconds": 1.0, "conditions": {"python": "3.9"}, "packages": ["x==1"],
        "declared_packages": ["x==1"], "runs": [make_run(1), make_run(2), make_run(3)],
    }
    return VersionRecord(**{**values, **changes})


class PairingTest(unittest.TestCase):
    def test_order_and_every_status_survive_saving(self) -> None:
        mixed = [make_run(1, Status.TIMEOUT), make_run(2, Status.FAIL), make_run(3, Status.ERROR)]
        pair = PairedRecord(version(BEFORE), version(AFTER, runs=mixed), 2.5)
        text = pair.to_json()
        loaded = PairedRecord.from_json(text)
        self.assertEqual(loaded, pair)
        self.assertEqual(loaded.to_json(), text)
        self.assertEqual(loaded.after.statuses, [Status.TIMEOUT, Status.FAIL, Status.ERROR])

    def test_missing_extra_or_reordered_runs_are_refused(self) -> None:
        one, two, three = make_run(1), make_run(2), make_run(3)
        for runs in ([], [one, two], [one, three, two], [one, one, two], [one, two, three, make_run(4)]):
            with self.subTest(numbers=[r.number for r in runs]), self.assertRaises(RecordError):
                version(BEFORE, runs=runs)

    def test_records_that_do_not_belong_together_are_refused(self) -> None:
        for change in ({"pr": "https://github.com/a/b/pull/2"}, {"test_id": "t.py::other"},
                       {"test_sha256": "0" * 64}, {"commit": "a" * 40}):
            with self.subTest(change=change), self.assertRaises(RecordError):
                PairedRecord(version(BEFORE), version(AFTER, **change), 0.0)
        with self.assertRaises(RecordError):
            PairedRecord(version(AFTER), version(BEFORE), 0.0)

    def test_differences_are_reported(self) -> None:
        after = version(AFTER, conditions={"python": "3.10"}, packages=["x==2"],
                        declared_packages=["x==1", "y==1"])
        self.assertEqual(PairedRecord(version(BEFORE), after, 0.0).differences(), {
            "conditions": ["python: 3.9 -> 3.10"],
            "installed_packages": ["- x==1", "+ x==2"], "declared_packages": ["+ y==1"]})

    def test_reclassify_needs_complete_evidence(self) -> None:
        good = read_run(1, exited(report(GOOD)), TOKEN)
        long_output = read_run(1, exited(b"x" * 9000 + report(GOOD)), TOKEN)
        lost = read_run(1, exited(report(GOOD) + b"x" * 9000), TOKEN)
        silent = read_run(1, exited(b"crashed\n", 1), TOKEN)
        forged = read_run(1, exited(report(GOOD) + report(GOOD, token="other")), TOKEN)
        stopped = read_run(1, SandboxResult(Outcome.TIMEOUT, None, b"", b"", 60.0), TOKEN)
        for run, enough in ((good, True), (long_output, True), (silent, True), (lost, False),
                            (forged, False), (stopped, False)):
            runs = [dataclasses.replace(run, number=n) for n in (1, 2, 3)]
            pair = PairedRecord(version(BEFORE, runs=runs), version(AFTER, runs=runs), 0.0)
            with self.subTest(run.detail or run.stdout[:20]):
                self.assertEqual(reclassify(pair), pair if enough else None)

    def test_malformed_files_are_refused(self) -> None:
        good = json.loads(PairedRecord(version(BEFORE), version(AFTER), 0.0).to_json())
        no_runs = {**good, "after": {k: v for k, v in good["after"].items() if k != "runs"}}
        bad_status = json.loads(json.dumps(good).replace('"pass"', '"maybe"'))
        for name, document in {"not an object": [], "no format": {}, "other format": {"format": "x"},
                               "no runs": no_runs, "unknown status": bad_status}.items():
            with self.subTest(name), self.assertRaises(RecordError):
                PairedRecord.from_json(json.dumps(document))
        with self.assertRaises(RecordError):
            PairedRecord.from_json("{broken")

    def test_records_cannot_be_edited(self) -> None:
        with self.assertRaises(dataclasses.FrozenInstanceError):
            version(BEFORE).side = AFTER  # type: ignore[misc]


if __name__ == "__main__":
    unittest.main()
