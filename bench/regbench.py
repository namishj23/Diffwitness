"""Read RegBench-Py pull request metadata from a pinned ORION checkout.

Only two values are read from each record: the PR URL and the PR number. The label comes
from the folder the record sits in. Nothing else in the records (titles, descriptions,
diffs, comments) is read or copied.

Label mapping, verified on 2026-12-30:
- The ORION paper (arXiv 2610.35223v1) defines "positive samples (regression-introducing
  PRs)" and "negative samples (clean PRs)", 77 of each.
- The ORION README stores the records in dataset/positive_pr/ and dataset/negative_pr/,
  and ORION's config.py maps the types "positive" and "negative" to those folders.
"""

from __future__ import annotations

import enum
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Tuple

ORION_REPOSITORY_URL = "https://github.com/wenwen-666/ORION"
ORION_PINNED_REVISION = "2460ebaa5caf5c9373d34f989b998700d6a145aa"
DATASET_DIRECTORY = "dataset"


class Label(str, enum.Enum):
    """Benchmark label of a pull request."""

    REGRESSION = "regression"
    CLEAN = "clean"


LABEL_BY_FOLDER: Mapping[str, Label] = {
    "positive_pr": Label.REGRESSION,
    "negative_pr": Label.CLEAN,
}

_PR_URL = re.compile(
    r"^https://github\.com/"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)/"
    r"(?P<repo>[A-Za-z0-9._-]+)/pull/(?P<number>[1-9][0-9]*)$"
)
_PR_FILE = re.compile(r"^pr_(?P<number>[1-9][0-9]*)\.json$")
_GIT_TIMEOUT_SECONDS = 60


class DatasetError(Exception):
    """The ORION checkout, or a record in it, is not what this code expects."""


@dataclass(frozen=True)
class BenchmarkPR:
    """One benchmark pull request: its link, as the dataset spells it, and its label."""

    url: str
    owner: str
    repo: str
    number: int
    label: Label

    @property
    def url_repository(self) -> str:
        """The owner/repo pair from the PR URL, lower-cased. Not yet the canonical identity."""
        return f"{self.owner}/{self.repo}".lower()


def parse_pr_url(url: object) -> Tuple[str, str, int]:
    """Split a GitHub pull request URL into owner, repository and PR number."""
    if not isinstance(url, str):
        raise DatasetError(f"PR URL must be a string, got {type(url).__name__}")
    match = _PR_URL.match(url)
    if match is None:
        raise DatasetError(f"not a GitHub pull request URL: {url!r}")
    return match["owner"], match["repo"], int(match["number"])


def _git(checkout: Path, *args: str) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(checkout), *args],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise DatasetError(f"could not run git in {checkout}: {error}") from error
    if completed.returncode != 0:
        detail = completed.stderr.strip().splitlines()[-1:] or ["no error output"]
        raise DatasetError(f"git {' '.join(args)} failed in {checkout}: {detail[0]}")
    return completed.stdout


def verify_checkout(orion_dir: Path, revision: str = ORION_PINNED_REVISION) -> None:
    """Fail unless orion_dir is a clean git checkout of exactly the pinned revision."""
    if not orion_dir.is_dir():
        raise DatasetError(f"ORION checkout not found: {orion_dir}")
    # Without this, git would answer for an enclosing repository (such as this project's).
    top_level = Path(_git(orion_dir, "rev-parse", "--show-toplevel").strip())
    if top_level.resolve() != orion_dir.resolve():
        raise DatasetError(
            f"{orion_dir} is not the top level of its own git checkout (git found {top_level})"
        )
    head = _git(orion_dir, "rev-parse", "HEAD").strip()
    if head != revision:
        raise DatasetError(f"ORION checkout is at {head}, expected pinned revision {revision}")
    changes = _git(orion_dir, "status", "--porcelain", "--untracked-files=all")
    if changes.strip():
        raise DatasetError(f"ORION checkout has local changes or untracked files: {orion_dir}")


def _reject_symlink(path: Path) -> None:
    if path.is_symlink():
        raise DatasetError(f"symbolic links are not allowed in the dataset: {path}")


def _read_record(path: Path) -> Dict[str, object]:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DatasetError(f"cannot read JSON record {path}: {error}") from error
    if not isinstance(record, dict):
        raise DatasetError(f"record is not a JSON object: {path}")
    return record


def load_prs(orion_dir: Path) -> List[BenchmarkPR]:
    """Load every benchmark PR, sorted by URL repository and PR number.

    The layout must be exactly dataset/<positive_pr|negative_pr>/<folder>/pr_<N>.json.
    Anything else (unknown folders, stray files, symbolic links, a PR number that differs
    between file name, URL and record, or a PR listed twice) raises DatasetError.
    """
    dataset = orion_dir / DATASET_DIRECTORY
    if not dataset.is_dir():
        raise DatasetError(f"dataset directory not found: {dataset}")
    found = sorted(entry.name for entry in dataset.iterdir())
    if found != sorted(LABEL_BY_FOLDER):
        raise DatasetError(f"expected dataset folders {sorted(LABEL_BY_FOLDER)}, found {found}")

    prs: List[BenchmarkPR] = []
    seen: Dict[Tuple[str, int], Path] = {}
    for folder in sorted(LABEL_BY_FOLDER):
        label = LABEL_BY_FOLDER[folder]
        side = dataset / folder
        _reject_symlink(side)
        for project_dir in sorted(side.iterdir()):
            _reject_symlink(project_dir)
            if not project_dir.is_dir():
                raise DatasetError(f"unexpected file outside a project folder: {project_dir}")
            for path in sorted(project_dir.iterdir()):
                _reject_symlink(path)
                file_match = _PR_FILE.match(path.name)
                if file_match is None or not path.is_file():
                    raise DatasetError(f"unexpected dataset entry: {path}")
                record = _read_record(path)
                owner, repo, url_number = parse_pr_url(record.get("url"))
                field_number = record.get("pr_number")
                if type(field_number) is not int:
                    raise DatasetError(f"pr_number is not an integer in {path}")
                file_number = int(file_match["number"])
                if not file_number == url_number == field_number:
                    raise DatasetError(
                        f"PR number disagrees in {path}: file {file_number}, "
                        f"URL {url_number}, pr_number {field_number}"
                    )
                pr = BenchmarkPR(
                    url=str(record["url"]),
                    owner=owner,
                    repo=repo,
                    number=url_number,
                    label=label,
                )
                key = (pr.url_repository, pr.number)
                if key in seen:
                    raise DatasetError(f"PR listed twice: {pr.url} in {seen[key]} and {path}")
                seen[key] = path
                prs.append(pr)
    return sorted(prs, key=lambda pr: (pr.url_repository, pr.number))
