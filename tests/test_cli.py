from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import List, Tuple
from unittest import mock

from bench.cli import main
from bench.identity import identities_to_json
from bench.split import render_json
from tests.fixtures import SYNTHETIC_REPOSITORIES, identities_for, make_prs, write_dataset


class CliTest(unittest.TestCase):
    """Runs the split command on a synthetic ORION tree (the pinned-revision check is stubbed)."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.orion = self.root / "ORION"
        self.repositories = self.root / "repositories.json"
        self.out = self.root / "data" / "split.json"
        patcher = mock.patch("bench.cli.verify_checkout")
        self.addCleanup(patcher.stop)
        self.verify = patcher.start()

    def write_inputs(self, spec: List[Tuple[str, int, int]]) -> None:
        write_dataset(self.orion, make_prs(spec))
        table = identities_for(name for name, _, _ in spec)
        self.repositories.write_text(render_json(identities_to_json(table, "2026-12-29")), "utf-8")

    def run_main(self, *args: str) -> Tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["split", "--orion", str(self.orion), "--repositories",
                         str(self.repositories), "--out", str(self.out), *args])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_writes_then_checks_byte_for_byte(self) -> None:
        self.write_inputs(SYNTHETIC_REPOSITORIES)
        code, stdout, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("tuning: 20 regression + 20 clean = 40 PRs", stdout)
        self.verify.assert_called_once_with(self.orion)
        first = self.out.read_bytes()
        self.assertEqual(self.run_main("--check")[0], 0)
        self.assertEqual(self.out.read_bytes(), first)  # --check writes nothing
        self.assertEqual(list(self.out.parent.glob(".*.tmp")), [])  # no temp files left

    def test_check_reports_a_changed_file(self) -> None:
        self.write_inputs(SYNTHETIC_REPOSITORIES)
        self.run_main()
        document = json.loads(self.out.read_text("utf-8"))
        document["sample"][0]["label"] = "clean"
        self.out.write_text(json.dumps(document, indent=2) + "\n", "utf-8")
        code, _, stderr = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("differs from a fresh run", stderr)

    def test_check_without_a_file(self) -> None:
        self.write_inputs(SYNTHETIC_REPOSITORIES)
        self.assertEqual(self.run_main("--check")[0], 1)

    def test_infeasible_split_stops_with_exit_code_4(self) -> None:
        self.write_inputs([("a/one", 15, 0), ("a/two", 15, 0), ("a/three", 0, 25)])
        code, _, stderr = self.run_main()
        self.assertEqual(code, 4)
        self.assertIn("no exact split", stderr)
        self.assertFalse(self.out.exists())

    def test_identity_file_must_match_the_dataset(self) -> None:
        self.write_inputs(SYNTHETIC_REPOSITORIES)
        document = json.loads(self.repositories.read_text("utf-8"))
        removed = document["repositories"].pop(0)
        self.repositories.write_text(json.dumps(document), "utf-8")
        code, _, stderr = self.run_main()
        self.assertEqual(code, 3)
        self.assertIn("no canonical identity", stderr)

        document["repositories"].extend([removed, {**removed, "url_repository": "extra/repo",
                                                   "github_id": 1, "full_name": "extra/repo"}])
        self.repositories.write_text(json.dumps(document), "utf-8")
        code, _, stderr = self.run_main()
        self.assertEqual(code, 3)
        self.assertIn("not in the dataset", stderr)

    def test_unreadable_identity_file(self) -> None:
        self.write_inputs(SYNTHETIC_REPOSITORIES)
        self.repositories.write_text("{broken", "utf-8")
        code, _, stderr = self.run_main()
        self.assertEqual(code, 3)
        self.assertIn("cannot read identity file", stderr)


if __name__ == "__main__":
    unittest.main()
