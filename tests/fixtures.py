"""Small, synthetic benchmark inputs for the bench tests. No real ORION data."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

from bench.identity import RepositoryIdentity
from bench.regbench import BenchmarkPR, Label

PROJECT = Path(__file__).resolve().parents[1]


def temporary_folder(test: unittest.TestCase) -> Path:
    """A new folder inside the project's git-ignored .sandbox/, deleted when the test ends."""
    base = PROJECT / ".sandbox"
    base.mkdir(mode=0o700, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=base, prefix="test-"))
    test.addCleanup(shutil.rmtree, folder)
    return folder


# Text placed in fake records' content fields. None of it may reach a split file.
CONTENT_MARKERS = ("TITLE-MARKER", "DESCRIPTION-MARKER", "DIFF-MARKER", "COMMENT-MARKER")

SIDE_BY_LABEL = {Label.REGRESSION: "positive_pr", Label.CLEAN: "negative_pr"}

# (owner/repo, regression PRs, clean PRs) for 40 synthetic repositories, including
# mixed-label ones. test_split checks the totals are at least 20 of each label.
SYNTHETIC_REPOSITORIES: List[Tuple[str, int, int]] = []
for _index in range(40):
    _regression, _clean = (_index * 7) % 4, (_index * 5) % 3
    if _regression == 0 and _clean == 0:
        _clean = 1
    SYNTHETIC_REPOSITORIES.append((f"owner{_index:02d}/repo{_index:02d}", _regression, _clean))


def make_prs(spec: Sequence[Tuple[str, int, int]]) -> List[BenchmarkPR]:
    """PRs numbered 1..n within each repository: regression PRs first, then clean."""
    prs: List[BenchmarkPR] = []
    for name, regression, clean in spec:
        owner, repo = name.split("/")
        labels = [Label.REGRESSION] * regression + [Label.CLEAN] * clean
        for number, label in enumerate(labels, start=1):
            url = f"https://github.com/{owner}/{repo}/pull/{number}"
            prs.append(BenchmarkPR(url=url, owner=owner, repo=repo, number=number, label=label))
    return prs


def identities_for(names: Iterable[str]) -> Dict[str, RepositoryIdentity]:
    """Give each owner/repo a distinct fake GitHub ID, in sorted-name order."""
    return {
        name.lower(): RepositoryIdentity(github_id=index, full_name=name)
        for index, name in enumerate(sorted(set(names)), start=1000)
    }


def write_record(root: Path, side: str, folder: str, number: int, record: object) -> Path:
    directory = root / "dataset" / side / folder
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"pr_{number}.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def full_record(number: int, url: str) -> Dict[str, object]:
    """A record shaped like ORION's, with marker text in every content field."""
    return {
        "pr_number": number,
        "url": url,
        "title": "TITLE-MARKER",
        "description": "DESCRIPTION-MARKER",
        "diff": "DIFF-MARKER",
        "comments": [{"author": "someone", "body": "COMMENT-MARKER"}],
        "pre_commit": "0" * 40,
        "post_commit": "1" * 40,
    }


def write_dataset(root: Path, prs: Iterable[BenchmarkPR]) -> Path:
    """Write a fake ORION dataset tree. Folder names imitate ORION's mixed naming."""
    for side in SIDE_BY_LABEL.values():
        (root / "dataset" / side).mkdir(parents=True, exist_ok=True)
    for pr in prs:
        folder = f"{pr.owner}-{pr.repo}" if pr.label is Label.CLEAN else pr.repo
        write_record(root, SIDE_BY_LABEL[pr.label], folder, pr.number, full_record(pr.number, pr.url))
    return root


def git(path: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(path), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=True, timeout=60,
    )
    return completed.stdout.strip()


def commit_all(path: Path) -> str:
    """Make path a git repository with everything committed; return the commit ID."""
    git(path, "init", "--quiet")
    git(path, "add", "--all")
    git(path, "commit", "--quiet", "--message", "fixture")
    return git(path, "rev-parse", "HEAD")
