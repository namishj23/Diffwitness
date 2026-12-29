"""Checks against the real ORION download in external/ORION (skipped when it is absent).

These tests read only PR links, numbers and folder labels, like the split itself.
"""

from __future__ import annotations

import contextlib
import io
import json
import unittest
from pathlib import Path

from bench.cli import DEFAULT_ORION, DEFAULT_REPOSITORIES, DEFAULT_SPLIT, load_identity_file, main
from bench.regbench import ORION_PINNED_REVISION, DatasetError, Label, load_prs, verify_checkout
from bench.split import (
    FINAL,
    SAMPLE_TARGET,
    TUNING,
    TUNING_TARGET,
    LabelCounts,
    build_split,
    render_json,
    split_to_json,
)

PROJECT = Path(__file__).resolve().parents[1]
ORION = PROJECT / DEFAULT_ORION


def orion_available() -> bool:
    try:
        verify_checkout(ORION, ORION_PINNED_REVISION)
    except DatasetError:
        return False
    return True


@unittest.skipUnless(orion_available(), f"no clean ORION checkout at {ORION_PINNED_REVISION}")
class RealSplitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.prs = load_prs(ORION)
        cls.identities = load_identity_file(PROJECT / DEFAULT_REPOSITORIES)
        cls.split = build_split(cls.prs, cls.identities)
        cls.committed = (PROJECT / DEFAULT_SPLIT).read_text(encoding="utf-8")

    def test_dataset_counts(self) -> None:
        self.assertEqual(len(self.prs), 154)
        self.assertEqual(LabelCounts.of(self.prs), LabelCounts(77, 77))
        self.assertEqual(len({self.identities[pr.url_repository].github_id for pr in self.prs}), 62)

    def test_committed_file_is_reproduced_byte_for_byte(self) -> None:
        self.assertEqual(render_json(split_to_json(self.split)), self.committed)
        again = build_split(self.prs, self.identities)
        self.assertEqual(render_json(split_to_json(again)), self.committed)

    def test_command_line_check_passes(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["split", "--check", "--orion", str(ORION),
                         "--repositories", str(PROJECT / DEFAULT_REPOSITORIES),
                         "--out", str(PROJECT / DEFAULT_SPLIT)])
        self.assertEqual(code, 0)

    def test_required_counts_and_separation(self) -> None:
        self.assertEqual(LabelCounts.of(self.split.prs(TUNING)), TUNING_TARGET)
        self.assertEqual(LabelCounts.of(self.split.prs(FINAL)), LabelCounts(57, 57))
        self.assertEqual(len(self.split.prs(FINAL)), 114)
        tuning = {r.identity.github_id for r in self.split.repositories(TUNING)}
        final = {r.identity.github_id for r in self.split.repositories(FINAL)}
        self.assertFalse(tuning & final)
        self.assertEqual(len(tuning) + len(final), 62)

    def test_sample(self) -> None:
        self.assertEqual(LabelCounts.of(self.split.sample), SAMPLE_TARGET)
        urls = [pr.url for pr in self.split.sample]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertTrue(set(urls) <= {pr.url for pr in self.split.prs(TUNING)})
        self.assertEqual([pr.label for pr in self.split.sample[:10]], [Label.REGRESSION] * 10)

    def test_committed_file_carries_no_orion_content(self) -> None:
        document = json.loads(self.committed)
        allowed = {"url", "repository", "number", "label", "split"}
        self.assertTrue(all(set(pr) == allowed for pr in document["prs"]))
        self.assertEqual(document["source"]["revision"], ORION_PINNED_REVISION)


if __name__ == "__main__":
    unittest.main()
