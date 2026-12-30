"""Order, resume and failure handling of the 20-PR evaluation. Synthetic results, no Docker."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List
from unittest import mock

from bench.cli import write_atomically
from bench.evaluate import INDEX_NAME, evaluate, inputs_fingerprint, sampled_urls
from bench.pairs import PairError, Versions, result_path
from bench.recipes import PLANS, REGRESSION, PairPlan
from sandbox.client import SandboxError
from sandbox.project import BuildFailure
from sandbox.results import AFTER, BEFORE, PairedRecord, Status
from tests.test_results import make_run, version

SPLIT = Path(__file__).resolve().parents[1] / "bench/data/split.json"
VERSIONS = Versions("a" * 40, "b" * 40, "2022-05-24T02:27:26Z")
RUNS = [1, 2, 3]


def record_for(url: str, plan: PairPlan, after: Status = Status.PASS) -> PairedRecord:
    same = {"pr": url, "test_id": plan.test_id}
    return PairedRecord(version(BEFORE, **same),
                        version(AFTER, runs=[make_run(n, after) for n in RUNS], **same), 2.0)


class EvaluateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.results = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.results)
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
        path.write_text(path.read_text("utf-8").replace('"seconds": 1.0', '"seconds": 9.0', 1), "utf-8")
        result_path(self.results, self.urls[1]).unlink()
        self.run_evaluation()
        self.assertEqual(self.ran, self.urls[:2])
        with mock.patch("sandbox.project.UV_IMAGE", "another uv"):  # changes the build files
            self.run_evaluation()
        self.assertEqual(self.ran, self.urls)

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
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        (folder / "split.json").write_text(json.dumps(document), "utf-8")
        with self.assertRaisesRegex(PairError, "not a tuning PR"):
            sampled_urls(folder / "split.json")

    def test_explanations_are_not_inputs_but_tests_are(self) -> None:
        plan = PLANS[REGRESSION.pr]
        reworded = PairPlan(plan.recipe, plan.test_id, "other words", plan.limits)
        self.assertEqual(inputs_fingerprint(plan, VERSIONS), inputs_fingerprint(reworded, VERSIONS))
        self.assertNotEqual(
            inputs_fingerprint(plan, VERSIONS), inputs_fingerprint(REGRESSION.plan, VERSIONS))


if __name__ == "__main__":
    unittest.main()
