"""Choosing which PR may be run, and building its Dockerfiles. No Docker."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench.pairs import PairError, load_versions, require_tuning, result_path, run_planned_pair
from bench.recipes import PLANS
from bench.regbench import DatasetError
from sandbox.client import SandboxError
from sandbox.project import Recipe, environment_dockerfile, run_pair, version_dockerfile
from sandbox.runner import Limits
from tests.fixtures import full_record, write_record

PROJECT = Path(__file__).resolve().parents[1]
SPLIT = PROJECT / "bench/data/split.json"
URL = "https://github.com/a/b/pull/5"
OLD, NEW = "a" * 40, "b" * 40
RECIPE = Recipe("https://github.com/a/b", "python@sha256:" + "0" * 64, ("r.txt",), {"X": "1"})
CUTOFF = "2022-05-24T02:27:26Z"


class TuningOnlyTest(unittest.TestCase):
    def test_every_final_test_pr_is_refused_and_every_tuning_pr_allowed(self) -> None:
        prs = json.loads(SPLIT.read_text("utf-8"))["prs"]
        for pr in prs:
            if pr["split"] == "tuning":
                require_tuning(SPLIT, pr["url"])
            else:
                with self.assertRaisesRegex(PairError, "not a tuning PR"):
                    require_tuning(SPLIT, pr["url"])
        self.assertEqual(len(prs), 154)

    def test_unknown_pr_and_missing_split_file(self) -> None:
        with self.assertRaises(PairError):
            require_tuning(SPLIT, URL)
        with self.assertRaisesRegex(PairError, "cannot read"):
            require_tuning(PROJECT / "absent.json", URL)

    def test_only_tuning_prs_have_plans(self) -> None:
        for url in PLANS:
            require_tuning(SPLIT, url)

    def test_a_final_test_pr_is_refused_before_anything_runs(self) -> None:
        prs = json.loads(SPLIT.read_text("utf-8"))["prs"]
        url = next(pr["url"] for pr in prs if pr["split"] == "final")
        with mock.patch("bench.pairs.run_pair") as run:
            with self.assertRaisesRegex(PairError, "not a tuning PR"):
                run_planned_pair(PROJECT, SPLIT, url)
        run.assert_not_called()

    def test_tuning_pr_without_a_plan(self) -> None:
        prs = json.loads(SPLIT.read_text("utf-8"))["prs"]
        url = next(p["url"] for p in prs if p["split"] == "tuning" and p["url"] not in PLANS)
        with self.assertRaisesRegex(PairError, "no recipe yet"):
            run_planned_pair(PROJECT, SPLIT, url)


class LoadVersionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def write(self, merged_at: object = "2022-05-24T02:27:26+00:00", before: str = OLD) -> None:
        write_record(self.root, "positive_pr", "b", 5, {
            **full_record(5, URL), "pre_commit": before, "post_commit": NEW, "merged_at": merged_at})

    def test_reads_commits_and_normalises_the_date(self) -> None:
        self.write()
        write_record(self.root, "negative_pr", "x-y", 5,
                     full_record(5, "https://github.com/x/y/pull/5"))
        versions = load_versions(self.root, URL)
        self.assertEqual((versions.before, versions.after, versions.merged_at), (OLD, NEW, CUTOFF))

    def test_bad_or_missing_records(self) -> None:
        with self.assertRaisesRegex(DatasetError, "PR not found"):
            load_versions(self.root, URL)
        for change in ({"merged_at": None}, {"merged_at": "2022-05-24"}, {"before": "abc"}):
            with self.subTest(change=change):
                self.write(**change)  # type: ignore[arg-type]
                with self.assertRaisesRegex(DatasetError, "bad commit IDs or merge date"):
                    load_versions(self.root, URL)

    def test_result_path(self) -> None:
        self.assertEqual(result_path(Path("r"), URL), Path("r/a-b-5.json"))


class DockerfileTest(unittest.TestCase):
    def test_packages_are_cut_off_and_commits_verified(self) -> None:
        environment = environment_dockerfile(RECIPE, OLD, CUTOFF)
        self.assertIn(f"UV_EXCLUDE_NEWER={CUTOFF}", environment)
        self.assertIn(OLD, environment)
        after = version_dockerfile(RECIPE, "env:1", NEW, OLD, "tests/t.py")
        self.assertIn(f"= {NEW}", after)
        self.assertIn(f"git checkout -q {OLD} -- tests/t.py", after)  # same test on both sides
        self.assertNotIn("uv pip install", after)  # both versions use the shared packages

    def test_unsafe_values_are_refused(self) -> None:
        image = "python@sha256:" + "0" * 64
        for build in (
            lambda: Recipe("https://example.com/a/b", image, ("r.txt",)),
            lambda: Recipe("https://github.com/a/b", "python:3.9", ("r.txt",)),
            lambda: Recipe("https://github.com/a/b", image, ("r.txt; rm -rf /",)),
            lambda: Recipe("https://github.com/a/b", image, ("r.txt",), {"X": "1\nRUN bad"}),
            lambda: environment_dockerfile(RECIPE, "main", CUTOFF),
            lambda: environment_dockerfile(RECIPE, OLD, "yesterday"),
            lambda: version_dockerfile(RECIPE, "env:1", "main", OLD, "t.py"),
            lambda: version_dockerfile(RECIPE, "env:1", NEW, "main", "t.py"),
            lambda: version_dockerfile(RECIPE, "env:1", NEW, OLD, "../t.py"),
            lambda: version_dockerfile(RECIPE, "env:1", NEW, OLD, "-t.py"),
            lambda: Recipe("https://github.com/a/b", image, ("r.txt",), packages=("a\nb",)),
            lambda: Recipe("https://github.com/a/b", image, ("r.txt",), prepare=("a \\",)),
            lambda: Recipe("https://github.com/a/b", image, ("r.txt",), system_packages=("a; b",)),
            lambda: run_pair(RECIPE, URL, OLD, NEW, CUTOFF, "--co", Limits()),
        ):
            with self.assertRaises(SandboxError):
                build()


if __name__ == "__main__":
    unittest.main()
