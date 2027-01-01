"""Look up a tuning PR's two versions and run its planned test on both.

Refuses any PR outside the tuning split, so final-test results cannot be seen early
(Roadmap v2 p.3). Labels are neither read nor recorded here.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Tuple

from bench.recipes import PLANS, RegressionPlan
from bench.regbench import DATASET_DIRECTORY, LABEL_BY_FOLDER, DatasetError, parse_pr_url
from sandbox.project import run_pair
from sandbox.results import PairedRecord

_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_MERGED = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(Z|\+00:00)$")


class PairError(Exception):
    """This PR cannot be run: it is not a tuning PR, or it has no plan."""


@dataclass(frozen=True)
class Versions:
    before: str
    after: str
    merged_at: str  # UTC, ending in Z


def require_tuning(split_file: Path, url: str) -> None:
    """Fail unless the frozen split puts this PR in tuning."""
    try:
        prs = json.loads(split_file.read_text("utf-8"))["prs"]
        sides = [pr["split"] for pr in prs if pr["url"] == url]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise PairError(f"cannot read the split file {split_file}: {error!r}") from error
    if sides != ["tuning"]:
        raise PairError(f"not a tuning PR, so it must not be run yet: {url}")


def load_record(orion_dir: Path, url: str) -> Dict[str, Any]:
    """One PR's whole ORION record. Callers must pick fields: it also holds later comments."""
    _, _, number = parse_pr_url(url)
    for side in sorted(LABEL_BY_FOLDER):
        for path in sorted((orion_dir / DATASET_DIRECTORY / side).glob(f"*/pr_{number}.json")):
            record = json.loads(path.read_text("utf-8"))
            if record.get("url") == url:
                return dict(record)
    raise DatasetError(f"PR not found in the ORION download: {url}")


def load_versions(orion_dir: Path, url: str) -> Versions:
    """Read the before commit, after commit and merge date of one PR from ORION."""
    record = load_record(orion_dir, url)
    before, after = str(record.get("pre_commit")), str(record.get("post_commit"))
    merged = _MERGED.match(str(record.get("merged_at")))
    if not _COMMIT.match(before) or not _COMMIT.match(after) or merged is None:
        raise DatasetError(f"bad commit IDs or merge date for {url}")
    return Versions(before, after, merged[1] + "Z")


def result_path(results_dir: Path, url: str) -> Path:
    owner, repo, number = parse_pr_url(url)
    return results_dir / f"{owner}-{repo}-{number}.json"


def unused_path(path: Path) -> Path:
    """The path, or the first free numbered one beside it (x.2.json), so no record is overwritten."""
    candidate, number = path, 1
    while candidate.exists():
        number += 1
        candidate = path.with_name(f"{path.stem}.{number}{path.suffix}")
    return candidate


def run_planned_pair(orion_dir: Path, split_file: Path, url: str) -> PairedRecord:
    require_tuning(split_file, url)
    plan = PLANS.get(url)
    if plan is None:
        raise PairError(f"no recipe yet for {url} (see bench/recipes.py)")
    versions = load_versions(orion_dir, url)
    return run_pair(plan.recipe, url, versions.before, versions.after, versions.merged_at,
                    plan.test_id, plan.limits, plan.test_commit, plan.test_file)


def run_regression(
    orion_dir: Path, split_file: Path, regression: RegressionPlan
) -> Tuple[PairedRecord, PairedRecord]:
    """Run the test from a project's fix on the PR's versions, then on the fixed version.

    Returns two records: before the PR and after it, then after it and at the fix commit. The
    second one shows that the test passes again once the project's own fix is in place.
    """
    require_tuning(split_file, regression.pr)
    versions, plan = load_versions(orion_dir, regression.pr), regression.plan

    def pair(old: str, new: str) -> PairedRecord:
        return run_pair(plan.recipe, regression.pr, old, new, versions.merged_at, plan.test_id,
                        plan.limits, plan.test_commit, plan.test_file)
    return (pair(versions.before, versions.after), pair(versions.after, regression.fix_commit))
