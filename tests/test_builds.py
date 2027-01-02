"""Build records, resume, slots and the published list. Synthetic builds, no Docker."""

from __future__ import annotations

import json
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Dict, List
from unittest import mock

from bench import build_recipes
from bench.build_recipes import BuildPlan
from bench.builds import (
    BUILT, FAILED, build_and_import, build_slot, check_build, load_attempts, summarise,
)
from bench.cli import write_atomically
from bench.pairs import PairError, Versions, result_path
from bench.recipes import FAILURE_CAUSES, PLANS, python
from sandbox.client import SandboxError
from sandbox.project import BuildFailure, Recipe, version_dockerfile
from sandbox.runner import Outcome, SandboxResult
from tests.fixtures import PROJECT, temporary_folder

URL = "https://github.com/a/b/pull/1"
PLAN = BuildPlan(Recipe("https://github.com/a/b", python("3.12.1-bookworm"), ("setup.py",)), ("b",))
VERSIONS = Versions("a" * 40, "b" * 40, "2022-05-24T02:27:26Z")
SPLIT = PROJECT / "bench/data/split.json"
INDEX = PROJECT / "bench/results/milestone1/evaluation.json"
SECONDS = {"environment": 3.0, "before": 1.0, "after": 1.5}


class CheckBuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self.results = temporary_folder(self)
        self.outcomes: List[Any] = []
        self.built = 0

    def check(self, plan: BuildPlan = PLAN, **options: Any) -> Any:
        def builder(_: BuildPlan, __: Versions) -> Dict[str, float]:
            self.built += 1
            outcome = self.outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return check_build(URL, plan, VERSIONS, self.results, write_atomically, builder=builder,
                           **options)

    def test_a_built_pr_is_recorded_and_not_built_again(self) -> None:
        self.outcomes = [SECONDS]
        attempt, new = self.check()
        self.assertEqual((attempt["state"], attempt["build_seconds"], new), (BUILT, SECONDS, True))
        again, new = self.check()
        self.assertEqual((again, new, self.built), (attempt, False, 1))

    def test_failures_keep_their_stage_cause_and_time(self) -> None:
        self.outcomes = [BuildFailure("after", {"environment": 3.0, "after": 1.0}, "no compiler")]
        attempt, _ = self.check()
        self.assertEqual((attempt["state"], attempt["stage"], attempt["cause"]),
                         (FAILED, "after", "no compiler"))
        self.assertEqual(attempt["build_seconds"], {"environment": 3.0, "after": 1.0})

    def test_a_failure_is_retried_on_request_or_with_a_new_recipe_and_history_is_kept(self) -> None:
        self.outcomes = [SandboxError("docker is down"), SandboxError("still down"), SECONDS]
        self.check()
        self.assertEqual(self.check()[1], False)
        self.check(retry_failed=True)
        changed = BuildPlan(PLAN.recipe, ("b", "b.extra"))
        self.assertEqual(self.check(changed)[0]["state"], BUILT)
        states = [x["state"] for x in load_attempts(result_path(self.results, URL), URL)]
        self.assertEqual(states, [FAILED, FAILED, BUILT])

    def test_two_builds_of_one_pr_at_once_lose_no_attempt_and_build_once(self) -> None:
        started, both = threading.Event(), []

        def slow(_: BuildPlan, __: Versions) -> Dict[str, float]:
            self.built += 1
            started.set()
            time.sleep(0.2)  # long enough for the second one to arrive
            return SECONDS

        def check() -> None:
            both.append(check_build(URL, PLAN, VERSIONS, self.results, write_atomically,
                                    builder=slow)[1])
        first, second = threading.Thread(target=check), threading.Thread(target=check)
        first.start()
        started.wait(5)
        second.start()
        first.join(5)
        second.join(5)
        self.assertEqual((both, self.built), ([True, False], 1))
        self.assertEqual(len(load_attempts(result_path(self.results, URL), URL)), 1)

    def test_a_record_of_another_pr_is_refused(self) -> None:
        self.outcomes = [SECONDS]
        self.check()
        with self.assertRaises(PairError):
            load_attempts(result_path(self.results, URL), URL + "2")


class BuildAndImportTest(unittest.TestCase):
    """The order and meaning of the checks, with Docker replaced."""

    def check(self, files: Dict[str, str], exit_code: int = 0) -> Dict[str, float]:
        images = {"environment": "e", "before": "image-before", "after": "image-after"}
        self.ran: List[str] = []

        def run(image: str, command: List[str], **_: Any) -> SandboxResult:
            if "find_spec" in command[2]:
                return SandboxResult(Outcome.EXITED, 0, files[image].encode() + b"\n", b"", 0.1)
            self.ran.append(image)
            return SandboxResult(Outcome.EXITED, exit_code, b"", b"No module named b", 0.1)
        with mock.patch("bench.builds.build_versions", return_value=(images, SECONDS)), \
                mock.patch("bench.builds.run_in_sandbox", run):
            return build_and_import(PLAN, VERSIONS)

    def test_only_the_before_version_is_imported(self) -> None:
        good = {"image-before": "/src/b/__init__.py", "image-after": "/src/b/__init__.py"}
        self.assertEqual(self.check(good), SECONDS)
        self.assertEqual(self.ran, ["image-before"])
        with self.assertRaises(BuildFailure) as caught:
            self.check(good, exit_code=1)
        self.assertEqual(caught.exception.stage, "before import")

    def test_a_released_copy_of_the_project_is_not_a_build(self) -> None:
        released = "/usr/local/lib/python3.12/site-packages/b/__init__.py"
        for side in ("before", "after"):
            files = {"image-before": "/src/b/__init__.py", "image-after": "/src/b/__init__.py"}
            files[f"image-{side}"] = released
            with self.subTest(side), self.assertRaises(BuildFailure) as caught:
                self.check(files)
            self.assertEqual(caught.exception.stage, f"{side} source")
            self.assertIn(released, caught.exception.detail)
        with self.subTest("missing"), self.assertRaises(BuildFailure):
            self.check({"image-before": "None", "image-after": "/src/b/__init__.py"})


class BuildSlotTest(unittest.TestCase):
    def test_a_taken_slot_makes_the_next_build_wait(self) -> None:
        folder = temporary_folder(self)
        waited: List[float] = []

        def stop(seconds: float) -> None:
            waited.append(seconds)
            raise TimeoutError
        with build_slot(folder, slots=1), mock.patch("bench.builds.time.sleep", stop):
            with self.assertRaises(TimeoutError), build_slot(folder, slots=1):
                self.fail("two builds got the same slot")
        self.assertEqual(waited, [1])
        with build_slot(folder, slots=1):  # free again
            pass


class DockerfileWithoutTestTest(unittest.TestCase):
    def test_the_source_is_left_exactly_as_it_is_at_the_commit(self) -> None:
        text = version_dockerfile(PLAN.recipe, "environment", "a" * 40)
        self.assertEqual(text.count("git checkout"), 1)
        self.assertNotIn(" -- ", text)
        self.assertIn(" -- t.py", version_dockerfile(PLAN.recipe, "e", "a" * 40, "b" * 40, "t.py"))


class SummaryTest(unittest.TestCase):
    def test_every_pr_appears_once_with_its_latest_state_and_no_label(self) -> None:
        results = temporary_folder(self)
        split = json.loads(SPLIT.read_text("utf-8"))["prs"]
        final = next(pr["url"] for pr in split if pr["split"] == "final")
        attempts = [{"state": FAILED, "stage": "before", "build_seconds": {}},
                    {"state": BUILT, "build_seconds": SECONDS}]
        write_atomically(result_path(results, final), json.dumps(
            {"format": "diffwitness-build/1", "pr": final, "attempts": attempts}))
        summary = summarise(SPLIT, results, INDEX, FAILURE_CAUSES)
        self.assertEqual([x["pr"] for x in summary["prs"]], [pr["url"] for pr in split])
        self.assertEqual(summary["counts"]["final"],
                         {BUILT: 1, FAILED: 0, "not tried": 113, "total": 114})
        self.assertEqual(summary["counts"]["tuning"],  # milestone 1's 18 and 2
                         {BUILT: 18, FAILED: 2, "not tried": 20, "total": 40})
        self.assertNotIn("regression", json.dumps(summary))
        self.assertNotIn("not named yet", json.dumps(summary))


class PlansTest(unittest.TestCase):
    def test_plans_are_for_known_prs_that_milestone_1_did_not_build(self) -> None:
        plans, causes = build_recipes.load()
        known = {pr["url"] for pr in json.loads(SPLIT.read_text("utf-8"))["prs"]}
        self.assertEqual(set(plans) - known, set())
        self.assertEqual(set(plans) & set(PLANS), set())
        self.assertEqual(set(causes) - set(plans), set())
        for url, plan in plans.items():
            with self.subTest(url):
                self.assertEqual(plan.recipe.repository.lower(),
                                 url.split("/pull/")[0].lower())
                self.assertTrue(plan.imports)


if __name__ == "__main__":
    unittest.main()
