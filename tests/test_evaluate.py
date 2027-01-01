"""Order, resume and failure handling of the 20-PR evaluation. Synthetic results, no Docker."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest import mock

from bench.cli import write_atomically
from bench.evaluate import INDEX_NAME, evaluate, inputs_fingerprint, sampled_urls
from bench.pairs import PairError, Versions, result_path
from bench.recipes import PLANS, REGRESSION, PairPlan
from sandbox.client import SandboxError
from sandbox.project import BuildFailure
from sandbox.results import AFTER, BEFORE, PairedRecord, Status, _judge, read_run, reclassify
from tests.fixtures import PROJECT, temporary_folder
from tests.test_results import ASSERTED, GOOD, RAISED, TOKEN, exited, phase, report, version

SPLIT = PROJECT / "bench/data/split.json"
RESULTS = PROJECT / "bench/results/milestone1"
VERSIONS = Versions("a" * 40, "b" * 40, "2022-05-24T02:27:26Z")
RUNS = [1, 2, 3]


REPORTS = {
    Status.PASS: report(GOOD),
    Status.FAIL: report([GOOD[0], phase("call", **ASSERTED), GOOD[2]], 1),
    Status.ERROR: report([GOOD[0], phase("call", **RAISED), GOOD[2]], 1),
}


def record_for(url: str, plan: PairPlan, after: Status = Status.PASS) -> PairedRecord:
    """A record whose runs carry real report text, classified by the current rules."""
    same = {"pr": url, "test_id": plan.test_id}
    before, later = ([read_run(n, exited(REPORTS[status]), TOKEN) for n in RUNS]
                     for status in (Status.PASS, after))
    return PairedRecord(version(BEFORE, runs=before, **same), version(AFTER, runs=later, **same), 2.0)


def failures_are_errors(evidence: Dict[str, Any]) -> Any:
    """Different classification rules: every failed phase is an error, even an assertion."""
    failed = any(x["outcome"] != "passed" for x in evidence["phases"])
    return (Status.ERROR, "new rules") if failed else (Status.PASS, "")


def reworded_rules(evidence: Dict[str, Any]) -> Any:
    """Different source text, same classification."""
    return _judge(evidence)


def lost_records(results: Path) -> List[Tuple[int, int]]:
    """Draw order and number of each attempt whose record file no longer holds its record."""
    lost = []
    for entry in json.loads((results / INDEX_NAME).read_text("utf-8"))["prs"]:
        for number, attempt in enumerate(entry["attempts"], start=1):
            if "record" in attempt:
                saved = (results / attempt["record"]).read_bytes()
                if hashlib.sha256(saved).hexdigest() != attempt["record_sha256"]:
                    lost.append((entry["draw_order"], number))
    return lost


class EvaluateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.results = temporary_folder(self)
        self.urls = sampled_urls(SPLIT)
        self.ran: List[str] = []
        self.failures: Dict[str, Exception] = {}
        self.after = Status.PASS
        patcher = mock.patch("bench.evaluate.load_versions", return_value=VERSIONS)
        self.addCleanup(patcher.stop)
        patcher.start()

    def run_evaluation(self, **options: Any) -> Dict[str, int]:
        self.ran = []

        def runner(url: str, plan: PairPlan, versions: Versions) -> PairedRecord:
            self.ran.append(url)
            if url in self.failures:
                raise self.failures[url]
            return record_for(url, plan, self.after)
        return evaluate(Path("unused"), SPLIT, self.results, write_atomically, runner=runner,
                        log=lambda _: None, **options)

    def index(self) -> Dict[str, Any]:
        return json.loads((self.results / INDEX_NAME).read_text("utf-8"))

    def test_runs_all_twenty_in_the_recorded_order_then_resumes_them(self) -> None:
        summary = self.run_evaluation()
        self.assertEqual(self.ran, self.urls)
        self.assertEqual(summary, {"sampled": 20, "attempted": 20, "built_on_both_versions": 20,
                                   "built_and_test_answered_on_both": 20, "failed": 0})
        saved = (self.results / INDEX_NAME).read_bytes()
        self.assertEqual(self.run_evaluation(), summary)
        self.assertEqual(self.ran, [])
        self.assertEqual((self.results / INDEX_NAME).read_bytes(), saved)

    def test_an_interrupted_run_keeps_finished_results_and_continues(self) -> None:
        self.failures[self.urls[4]] = KeyboardInterrupt()  # type: ignore[assignment]
        with self.assertRaises(KeyboardInterrupt):
            self.run_evaluation(only=[1, 2, 3, 4, 5])
        self.failures = {}
        self.run_evaluation()
        self.assertEqual(self.ran, self.urls[4:])

    def test_failures_are_recorded_with_stage_cause_and_time_and_never_replaced(self) -> None:
        url = self.urls[1]
        self.failures[url] = BuildFailure("after", {"environment": 5.0, "before": 2.0, "after": 1.5},
                                          "compiler missing")
        self.failures[self.urls[2]] = SandboxError("container did not run")
        summary = self.run_evaluation()
        self.assertEqual((summary["built_on_both_versions"], summary["failed"]), (18, 2))
        entries = self.index()["prs"]
        self.assertEqual([e["pr"] for e in entries], self.urls)
        attempt = entries[1]["attempts"][0]
        self.assertEqual((attempt["stage"], attempt["cause"]), ("after build", "compiler missing"))
        self.assertEqual(attempt["build_seconds"]["after"], 1.5)
        self.assertEqual(entries[1]["named_cause"], "not named yet")
        self.assertNotIn("named_cause", entries[0])
        self.assertIn("last commit", entries[0]["note"])
        self.assertFalse(result_path(self.results, url).exists())

    def test_failed_prs_are_retried_only_on_request_and_history_is_kept(self) -> None:
        url = self.urls[1]
        self.failures[url] = SandboxError("first try")
        self.run_evaluation()
        self.run_evaluation()
        self.assertEqual(self.ran, [])
        self.failures = {}
        summary = self.run_evaluation(retry_failed=True)
        self.assertEqual(self.ran, [url])
        self.assertEqual(summary["failed"], 0)
        states = [a["state"] for a in self.index()["prs"][1]["attempts"]]
        self.assertEqual(states, ["failed", "done"])

    def test_changed_inputs_or_damaged_records_are_run_again(self) -> None:
        self.run_evaluation()
        path = result_path(self.results, self.urls[0])
        path.write_text(path.read_text("utf-8").replace('"seconds": 1.25', '"seconds": 9.5', 1), "utf-8")
        result_path(self.results, self.urls[1]).unlink()
        self.run_evaluation()
        self.assertEqual(self.ran, self.urls[:2])
        with mock.patch("sandbox.project.UV_IMAGE", "another uv"):  # changes the build files
            self.run_evaluation()
        self.assertEqual(self.ran, self.urls)

    def test_changed_classification_rules_reclassify_saved_results_without_a_rerun(self) -> None:
        self.after = Status.FAIL
        self.run_evaluation()
        first = self.index()["prs"][0]["attempts"][0]
        self.assertEqual(first["statuses"]["after"], ["fail"] * 3)
        with mock.patch("sandbox.results._judge", failures_are_errors):
            summary = self.run_evaluation()
            self.assertEqual(self.ran, [])  # nothing was built or run again
            self.assertEqual(summary["built_and_test_answered_on_both"], 0)
            original, again = self.index()["prs"][0]["attempts"]
            self.assertEqual(original, first)  # history is kept
            self.assertEqual(again["statuses"]["after"], ["error"] * 3)
            self.assertEqual(again["started_utc"], first["started_utc"])  # same measurement
            self.assertNotEqual(again["classification_sha256"], first["classification_sha256"])
            saved = PairedRecord.from_json((self.results / again["record"]).read_text("utf-8"))
            self.assertEqual(saved.after.statuses, [Status.ERROR] * 3)
            self.assertEqual([r.seconds for r in saved.after.runs], [1.25] * 3)
            self.run_evaluation()
            self.assertEqual(len(self.index()["prs"][0]["attempts"]), 2)  # now current: resumed

    def test_new_attempts_never_overwrite_an_earlier_record(self) -> None:
        self.after = Status.FAIL
        self.run_evaluation(only=[1])
        with mock.patch("sandbox.results._judge", failures_are_errors):
            self.run_evaluation(only=[1])  # reclassified, with another outcome
        self.after = Status.PASS
        with mock.patch("sandbox.project.UV_IMAGE", "another uv"):
            self.run_evaluation(only=[1])  # changed inputs, so run again
        self.assertEqual(self.ran, self.urls[:1])
        attempts = self.index()["prs"][0]["attempts"]
        self.assertEqual(len({attempt["record"] for attempt in attempts}), 3)
        self.assertEqual(lost_records(self.results), [])

    def test_an_unchanged_record_is_not_saved_twice(self) -> None:
        self.run_evaluation(only=[1])
        with mock.patch("sandbox.results._judge", reworded_rules):
            self.run_evaluation(only=[1])
        first, again = self.index()["prs"][0]["attempts"]
        self.assertNotEqual(first["classification_sha256"], again["classification_sha256"])
        self.assertEqual(first["record"], again["record"])
        self.assertEqual(len(list(self.results.glob("*.json"))), 2)  # the index and one record

    def test_results_without_enough_evidence_are_run_again(self) -> None:
        self.run_evaluation(only=[1])
        with mock.patch("sandbox.results._judge", failures_are_errors), \
                mock.patch("bench.evaluate.reclassify", return_value=None):
            self.run_evaluation(only=[1])
        self.assertEqual(self.ran, self.urls[:1])

    def test_build_failures_do_not_depend_on_the_classification_rules(self) -> None:
        self.failures[self.urls[1]] = BuildFailure("environment", {"environment": 1.0}, "gone")
        self.run_evaluation(only=[2])
        with mock.patch("sandbox.results._judge", failures_are_errors):
            self.run_evaluation(only=[2])
        self.assertEqual(self.ran, [])
        self.assertEqual(len(self.index()["prs"][1]["attempts"]), 1)

    def test_errors_in_the_runs_do_not_count_as_answers(self) -> None:
        self.after = Status.ERROR
        summary = self.run_evaluation(only=[1])
        self.assertEqual(summary["built_on_both_versions"], 1)
        self.assertEqual(summary["built_and_test_answered_on_both"], 0)

    def test_an_index_for_another_order_is_refused(self) -> None:
        self.run_evaluation(only=[1])
        document = self.index()
        document["prs"].reverse()
        (self.results / INDEX_NAME).write_text(json.dumps(document), "utf-8")
        with self.assertRaisesRegex(PairError, "different sample or order"):
            self.run_evaluation()


class PlansTest(unittest.TestCase):
    def test_plans_cover_exactly_the_sample_in_order(self) -> None:
        self.assertEqual(list(PLANS), sampled_urls(SPLIT))

    def test_a_sample_with_a_final_test_pr_is_refused(self) -> None:
        document = json.loads(SPLIT.read_text("utf-8"))
        final = next(pr["url"] for pr in document["prs"] if pr["split"] == "final")
        document["sample"][0]["url"] = final
        folder = temporary_folder(self)
        (folder / "split.json").write_text(json.dumps(document), "utf-8")
        with self.assertRaisesRegex(PairError, "not a tuning PR"):
            sampled_urls(folder / "split.json")

    def test_explanations_are_not_inputs_but_tests_are(self) -> None:
        plan = PLANS[REGRESSION.pr]
        reworded = PairPlan(plan.recipe, plan.test_id, "other words", plan.limits)
        self.assertEqual(inputs_fingerprint(plan, VERSIONS), inputs_fingerprint(reworded, VERSIONS))
        self.assertNotEqual(
            inputs_fingerprint(plan, VERSIONS), inputs_fingerprint(REGRESSION.plan, VERSIONS))


class SavedResultsTest(unittest.TestCase):
    """The committed measurements, checked against today's classification rules."""

    def test_every_saved_record_still_gets_the_same_statuses(self) -> None:
        checked = 0
        for path in sorted(RESULTS.glob("*.json")):
            if path.name == INDEX_NAME:
                continue
            with self.subTest(path.name):
                record = PairedRecord.from_json(path.read_text("utf-8"))
                self.assertEqual(reclassify(record), record)
                checked += 1
        self.assertEqual(checked, 20)  # 18 sampled PRs and 2 regression records

    def test_only_the_known_first_attempts_have_lost_their_records(self) -> None:
        """The first pass's records were overwritten before they were committed (D32)."""
        finished = [number for number in range(1, 21) if number not in (11, 20)]
        self.assertEqual(lost_records(RESULTS), [(number, 1) for number in finished])


if __name__ == "__main__":
    unittest.main()
