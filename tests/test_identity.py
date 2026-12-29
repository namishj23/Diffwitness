from __future__ import annotations

import json
import subprocess
import unittest
from typing import Dict, List
from unittest import mock

from bench.identity import (
    IDENTITY_FORMAT,
    IdentityError,
    RepositoryIdentity,
    check_consistent,
    fetch_with_gh,
    identities_from_json,
    identities_to_json,
    resolve,
    validate_repository_name,
)

UVICORN = RepositoryIdentity(github_id=92946971, full_name="Kludex/uvicorn")


class NameValidationTest(unittest.TestCase):
    def test_accepts_owner_repo(self) -> None:
        for name in ("Kludex/uvicorn", "py-pdf/fpdf2", "fsspec/filesystem_spec", "a/b.c"):
            with self.subTest(name=name):
                self.assertEqual(validate_repository_name(name), name)

    def test_rejects_anything_else(self) -> None:
        for name in ("", "a", "a/b/c", "-a/b", "a-/b", "a/b c", "--help/x", None, 3):
            with self.subTest(name=name), self.assertRaises(IdentityError):
                validate_repository_name(name)


class ResolveTest(unittest.TestCase):
    def test_renamed_repositories_share_one_identity(self) -> None:
        calls: List[str] = []

        def fake_fetch(name: str) -> RepositoryIdentity:
            calls.append(name)
            return UVICORN

        table = resolve(["encode/uvicorn", "Kludex/uvicorn", "kludex/uvicorn"], fetch=fake_fetch)
        self.assertEqual(calls, ["encode/uvicorn", "kludex/uvicorn"])  # lower-cased, deduplicated
        self.assertEqual(table, {"encode/uvicorn": UVICORN, "kludex/uvicorn": UVICORN})

    def test_forks_stay_separate(self) -> None:
        ids = {"ytdl-org/youtube-dl": 1, "yt-dlp/yt-dlp": 2}  # fake IDs; forks differ
        table = resolve(ids, fetch=lambda name: RepositoryIdentity(ids[name], name))
        self.assertEqual(len({identity.github_id for identity in table.values()}), 2)

    def test_inconsistent_answers_are_rejected(self) -> None:
        with self.assertRaisesRegex(IdentityError, "has two names"):
            check_consistent({"a/x": RepositoryIdentity(1, "a/x"), "b/x": RepositoryIdentity(1, "b/x")})
        with self.assertRaisesRegex(IdentityError, "has two GitHub IDs"):
            check_consistent({"a/x": RepositoryIdentity(1, "a/x"), "b/x": RepositoryIdentity(2, "A/x")})


class IdentityFileTest(unittest.TestCase):
    TABLE: Dict[str, RepositoryIdentity] = {"encode/uvicorn": UVICORN, "kludex/uvicorn": UVICORN}

    def test_round_trip(self) -> None:
        document = identities_to_json(self.TABLE, "2026-12-29")
        self.assertEqual(document["format"], IDENTITY_FORMAT)
        self.assertEqual(document["resolved_on_utc"], "2026-12-29")
        reloaded = identities_from_json(json.loads(json.dumps(document)))
        self.assertEqual(reloaded, self.TABLE)

    def test_rejects_bad_files(self) -> None:
        good = identities_to_json(self.TABLE, "2026-12-29")
        entry = good["repositories"][0]  # type: ignore[index]
        cases = {
            "wrong format": {**good, "format": "other/1"},
            "bad date": {**good, "resolved_on_utc": "29 Dec"},
            "no list": {**good, "repositories": None},
            "upper-case key": {**good, "repositories": [{**entry, "url_repository": "Encode/uvicorn"}]},
            "duplicate key": {**good, "repositories": [entry, entry]},
            "boolean id": {**good, "repositories": [{**entry, "github_id": True}]},
            "zero id": {**good, "repositories": [{**entry, "github_id": 0}]},
            "string id": {**good, "repositories": [{**entry, "github_id": "92946971"}]},
            "bad name": {**good, "repositories": [{**entry, "full_name": "not a name"}]},
        }
        for case, document in cases.items():
            with self.subTest(case=case), self.assertRaises(IdentityError):
                identities_from_json(document)

    def test_rejects_bad_dates_when_writing(self) -> None:
        with self.assertRaises(IdentityError):
            identities_to_json(self.TABLE, "2026-12-29T00:00")


class FetchWithGhTest(unittest.TestCase):
    def run_with(self, completed: subprocess.CompletedProcess) -> mock.MagicMock:
        patcher = mock.patch("bench.identity.subprocess.run", return_value=completed)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_reads_id_and_full_name(self) -> None:
        body = json.dumps({"id": 92946971, "full_name": "Kludex/uvicorn", "fork": False})
        run = self.run_with(subprocess.CompletedProcess([], 0, stdout=body, stderr=""))
        self.assertEqual(fetch_with_gh("encode/uvicorn"), UVICORN)
        command = run.call_args.args[0]
        self.assertEqual(command, ["gh", "api", "--method", "GET", "repos/encode/uvicorn"])
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_failed_lookup(self) -> None:
        self.run_with(subprocess.CompletedProcess([], 1, stdout="", stderr="HTTP 404: Not Found"))
        with self.assertRaisesRegex(IdentityError, "HTTP 404"):
            fetch_with_gh("gone/away")

    def test_bad_responses(self) -> None:
        for body in ("not json", "[]", json.dumps({"full_name": "a/b"}), json.dumps({"id": 1})):
            with self.subTest(body=body):
                self.run_with(subprocess.CompletedProcess([], 0, stdout=body, stderr=""))
                with self.assertRaises(IdentityError):
                    fetch_with_gh("a/b")

    def test_unsafe_name_never_reaches_the_cli(self) -> None:
        run = self.run_with(subprocess.CompletedProcess([], 0, stdout="{}", stderr=""))
        with self.assertRaises(IdentityError):
            fetch_with_gh("--hostname/evil")
        run.assert_not_called()

    def test_missing_cli(self) -> None:
        with mock.patch("bench.identity.subprocess.run", side_effect=FileNotFoundError("gh")):
            with self.assertRaisesRegex(IdentityError, "could not run the GitHub CLI"):
                fetch_with_gh("a/b")


if __name__ == "__main__":
    unittest.main()
