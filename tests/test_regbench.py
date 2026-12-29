from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from bench.regbench import (
    LABEL_BY_FOLDER,
    DatasetError,
    Label,
    load_prs,
    parse_pr_url,
    verify_checkout,
)
from tests.fixtures import commit_all, full_record, make_prs, write_dataset, write_record


class LabelMappingTest(unittest.TestCase):
    def test_mapping_matches_the_verified_orion_definition(self) -> None:
        # ORION paper: positive = regression-introducing PRs, negative = clean PRs.
        self.assertEqual(
            dict(LABEL_BY_FOLDER),
            {"positive_pr": Label.REGRESSION, "negative_pr": Label.CLEAN},
        )


class ParsePrUrlTest(unittest.TestCase):
    def test_parses_owner_repo_and_number(self) -> None:
        self.assertEqual(
            parse_pr_url("https://github.com/pylint-dev/astroid/pull/2459"),
            ("pylint-dev", "astroid", 2459),
        )

    def test_rejects_other_urls(self) -> None:
        for url in (
            "https://github.com/a/b/issues/1",
            "http://github.com/a/b/pull/1",
            "https://github.com/a/b/pull/0",
            "https://github.com/a/b/pull/1/files",
            "https://example.com/a/b/pull/1",
            "https://github.com/-a/b/pull/1",
            None,
            12,
        ):
            with self.subTest(url=url), self.assertRaises(DatasetError):
                parse_pr_url(url)


class LoadPrsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def test_loads_labels_from_folders_in_sorted_order(self) -> None:
        prs = make_prs([("Org/beta", 1, 1), ("org/alpha", 2, 0)])
        write_dataset(self.root, prs)
        loaded = load_prs(self.root)
        self.assertEqual(
            [(pr.url_repository, pr.number, pr.label) for pr in loaded],
            [
                ("org/alpha", 1, Label.REGRESSION),
                ("org/alpha", 2, Label.REGRESSION),
                ("org/beta", 1, Label.REGRESSION),
                ("org/beta", 2, Label.CLEAN),
            ],
        )

    def test_missing_dataset_directory(self) -> None:
        with self.assertRaisesRegex(DatasetError, "dataset directory not found"):
            load_prs(self.root)

    def test_unknown_top_level_folder(self) -> None:
        write_dataset(self.root, make_prs([("a/b", 1, 0)]))
        (self.root / "dataset" / "new202506").mkdir()
        with self.assertRaisesRegex(DatasetError, "expected dataset folders"):
            load_prs(self.root)

    def test_stray_file_beside_project_folders(self) -> None:
        write_dataset(self.root, make_prs([("a/b", 1, 0)]))
        (self.root / "dataset" / "positive_pr" / "notes.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(DatasetError, "unexpected file outside a project folder"):
            load_prs(self.root)

    def test_unexpected_file_name(self) -> None:
        write_dataset(self.root, make_prs([("a/b", 1, 0)]))
        (self.root / "dataset" / "positive_pr" / "b" / "README.md").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(DatasetError, "unexpected dataset entry"):
            load_prs(self.root)

    def test_number_disagreement(self) -> None:
        write_dataset(self.root, [])
        write_record(self.root, "positive_pr", "b", 5,
                     full_record(5, "https://github.com/a/b/pull/6"))
        with self.assertRaisesRegex(DatasetError, "PR number disagrees"):
            load_prs(self.root)

    def test_pr_number_must_be_an_integer(self) -> None:
        for bad in (True, "5", 5.0, None):
            with self.subTest(pr_number=bad):
                shutil.rmtree(self.root / "dataset", ignore_errors=True)
                write_dataset(self.root, [])
                record = full_record(5, "https://github.com/a/b/pull/5")
                record["pr_number"] = bad
                write_record(self.root, "positive_pr", "b", 5, record)
                with self.assertRaisesRegex(DatasetError, "pr_number is not an integer"):
                    load_prs(self.root)

    def test_malformed_url(self) -> None:
        write_dataset(self.root, [])
        write_record(self.root, "negative_pr", "b", 5, full_record(5, "not a url"))
        with self.assertRaisesRegex(DatasetError, "not a GitHub pull request URL"):
            load_prs(self.root)

    def test_invalid_json_and_non_object(self) -> None:
        write_dataset(self.root, [])
        path = write_record(self.root, "negative_pr", "b", 5, [1, 2])
        with self.assertRaisesRegex(DatasetError, "not a JSON object"):
            load_prs(self.root)
        path.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(DatasetError, "cannot read JSON record"):
            load_prs(self.root)

    def test_same_pr_in_both_folders(self) -> None:
        write_dataset(self.root, [])
        record = full_record(5, "https://github.com/a/b/pull/5")
        write_record(self.root, "positive_pr", "b", 5, record)
        write_record(self.root, "negative_pr", "a-b", 5, record)
        with self.assertRaisesRegex(DatasetError, "PR listed twice"):
            load_prs(self.root)

    def test_url_owner_case_does_not_hide_a_duplicate(self) -> None:
        write_dataset(self.root, [])
        write_record(self.root, "positive_pr", "b", 5, full_record(5, "https://github.com/A/b/pull/5"))
        write_record(self.root, "positive_pr", "b2", 5, full_record(5, "https://github.com/a/b/pull/5"))
        with self.assertRaisesRegex(DatasetError, "PR listed twice"):
            load_prs(self.root)

    @unittest.skipUnless(hasattr(os, "symlink"), "symbolic links not supported")
    def test_symbolic_links_are_rejected(self) -> None:
        write_dataset(self.root, make_prs([("a/b", 1, 0)]))
        target = self.root / "dataset" / "positive_pr" / "b" / "pr_1.json"
        link = self.root / "dataset" / "positive_pr" / "b" / "pr_2.json"
        link.symlink_to(target)
        with self.assertRaisesRegex(DatasetError, "symbolic links are not allowed"):
            load_prs(self.root)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class VerifyCheckoutTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        write_dataset(self.root, make_prs([("a/b", 1, 1)]))
        self.revision = commit_all(self.root)

    def test_accepts_clean_checkout_at_the_pinned_revision(self) -> None:
        verify_checkout(self.root, revision=self.revision)

    def test_rejects_another_revision(self) -> None:
        with self.assertRaisesRegex(DatasetError, "expected pinned revision"):
            verify_checkout(self.root, revision="0" * 40)

    def test_rejects_local_changes(self) -> None:
        (self.root / "extra.json").write_text(json.dumps({}), encoding="utf-8")
        with self.assertRaisesRegex(DatasetError, "local changes or untracked files"):
            verify_checkout(self.root, revision=self.revision)

    def test_rejects_missing_directory(self) -> None:
        with self.assertRaisesRegex(DatasetError, "ORION checkout not found"):
            verify_checkout(self.root / "absent", revision=self.revision)

    def test_rejects_a_folder_that_is_not_its_own_git_checkout(self) -> None:
        # A plain folder, and a folder nested inside another checkout, are both refused.
        plain = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, plain)
        nested = self.root / "dataset"
        for folder in (plain, nested):
            with self.subTest(folder=folder.name), self.assertRaisesRegex(
                DatasetError, "not the top level of its own git checkout|--show-toplevel failed"
            ):
                verify_checkout(folder, revision=self.revision)


if __name__ == "__main__":
    unittest.main()
