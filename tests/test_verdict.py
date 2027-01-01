"""The verdict rules (DECISIONS.md D31), in the order they apply. No Docker."""

from __future__ import annotations

import unittest
from typing import Dict, List, Tuple

from sandbox.results import AFTER, BEFORE, PairedRecord, Status
from tests.test_evaluate import RESULTS
from tests.test_results import make_run, version
from verdict import Verdict, decide

LETTERS = {"P": Status.PASS, "F": Status.FAIL, "E": Status.ERROR, "T": Status.TIMEOUT}


def runs(text: str) -> List[Status]:
    return [LETTERS[letter] for letter in text]


class DecideTest(unittest.TestCase):
    def check(self, cases: Dict[str, Tuple[str, str, Verdict]]) -> None:
        for name, (old, new, expected) in cases.items():
            with self.subTest(name, old=old, new=new):
                self.assertIs(decide(runs(old), runs(new)), expected)

    def test_anything_but_three_runs_on_each_side_is_invalid(self) -> None:
        self.check({
            "too few old runs": ("PP", "FFF", Verdict.INVALID),
            "too many old runs": ("PPPP", "FFF", Verdict.INVALID),
            "too few new runs": ("PPP", "FF", Verdict.INVALID),
            "too many new runs": ("PPP", "FFFF", Verdict.INVALID),
            "two runs on both sides": ("PP", "FF", Verdict.INVALID),
            "no runs": ("", "", Verdict.INVALID),
        })

    def test_an_error_or_timeout_in_any_run_is_invalid(self) -> None:
        self.check({
            "error on old": ("PPE", "FFF", Verdict.INVALID),
            "errors on new": ("PPP", "EEE", Verdict.INVALID),
            "timeout on old": ("TPP", "FFF", Verdict.INVALID),
            "timeout on new": ("PPP", "PPT", Verdict.INVALID),
            "error beats flaky": ("PFE", "FFF", Verdict.INVALID),
            "error on new beats flaky old": ("PFP", "EEE", Verdict.INVALID),
        })

    def test_runs_that_disagree_on_either_side_are_flaky(self) -> None:
        self.check({
            "old runs disagree": ("PFP", "FFF", Verdict.FLAKY),
            "new runs disagree": ("PPP", "PFP", Verdict.FLAKY),
            "only the last new run disagrees": ("PPP", "FFP", Verdict.FLAKY),
            "old runs disagree, new all pass": ("PFP", "PPP", Verdict.FLAKY),
            "flaky beats failing baseline": ("FFF", "PFP", Verdict.FLAKY),
        })

    def test_a_test_that_always_failed_on_old_is_invalid(self) -> None:
        self.check({
            "fails then passes": ("FFF", "PPP", Verdict.INVALID),
            "fails on both": ("FFF", "FFF", Verdict.INVALID),
        })

    def test_a_test_that_always_passed_on_old_is_decided_by_new(self) -> None:
        self.check({
            "passes then fails": ("PPP", "FFF", Verdict.CHANGED),
            "passes on both": ("PPP", "PPP", Verdict.SAME),
        })


class RecordedStatusesTest(unittest.TestCase):
    """decide takes VersionRecord.statuses directly, also after a record was saved and read."""

    def test_every_status_of_a_saved_and_reloaded_record(self) -> None:
        expected = {Status.PASS: Verdict.SAME, Status.FAIL: Verdict.CHANGED,
                    Status.ERROR: Verdict.INVALID, Status.TIMEOUT: Verdict.INVALID}
        self.assertEqual(set(expected), set(Status))
        for status, verdict in expected.items():
            with self.subTest(status.value):
                after = version(AFTER, runs=[make_run(n, status) for n in (1, 2, 3)])
                pair = PairedRecord.from_json(PairedRecord(version(BEFORE), after, 1.0).to_json())
                self.assertIs(decide(pair.before.statuses, pair.after.statuses), verdict)

    def test_anything_but_a_status_is_refused_not_called_invalid(self) -> None:
        """evaluation.json stores plain words. As Invalid, they would hide real regressions."""
        good = version(BEFORE)
        cases = {
            "saved words, both sides": (["pass"] * 3, ["fail"] * 3),
            "saved words, new side": (good.statuses, ["fail"] * 3),
            "whole runs": (good.runs, good.runs),
            "wrong type and wrong count": (["pass"], good.statuses),
        }
        for name, (old, new) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(TypeError, "expected Status values"):
                decide(old, new)  # type: ignore[arg-type]

    def test_the_reproduced_regression_is_changed_and_its_fix_undoes_it(self) -> None:
        names = ("regression-sympy-sympy-19425.json", "regression-sympy-sympy-19425-fixed.json")
        pr, fixed = (PairedRecord.from_json((RESULTS / x).read_text("utf-8")) for x in names)
        self.assertIs(decide(pr.before.statuses, pr.after.statuses), Verdict.CHANGED)
        self.assertIs(decide(pr.before.statuses, fixed.after.statuses), Verdict.SAME)


if __name__ == "__main__":
    unittest.main()
