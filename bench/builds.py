"""Find out which benchmark PRs build on both versions (milestone 2, DECISIONS.md D39).

Builds only. No project test is run, and no label is read: a PR's record says whether it builds
and nothing about what it changed. Each PR has its own file that keeps every attempt, so several
processes can work on different PRs at once.
"""

from __future__ import annotations

import contextlib
import dataclasses
import datetime
import fcntl
import hashlib
import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from bench.build_recipes import BuildPlan, load
from bench.pairs import PairError, Versions, load_versions, result_path
from sandbox.client import STAGING_ROOT, SandboxError
from sandbox.project import (
    ENVIRONMENT, BuildFailure, build_versions, environment_dockerfile, version_dockerfile,
)
from sandbox.results import BEFORE
from sandbox.runner import Limits, Outcome, run_in_sandbox

RECORD_FORMAT = "diffwitness-build/1"
SUMMARY_FORMAT = "diffwitness-builds/1"
BUILT, FAILED = "built", "failed"
MAX_BUILDS = 4  # at once on this machine, over all processes
IMPORT_LIMITS = Limits(seconds=180, memory_mib=2048, cpus=2, processes=256)

Attempt = Dict[str, Any]
Writer = Callable[[Path, str], None]
Builder = Callable[[BuildPlan, Versions], Dict[str, float]]


@contextlib.contextmanager
def build_slot(folder: Path = STAGING_ROOT, slots: int = MAX_BUILDS) -> Iterator[None]:
    """Wait for one of the machine's build slots. The system frees it if this process dies."""
    folder.mkdir(mode=0o700, exist_ok=True)
    while True:
        for number in range(slots):
            with open(folder / f"build-slot-{number}.lock", "w") as handle:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                yield
                return
        time.sleep(1)


@contextlib.contextmanager
def _one_at_a_time(name: str) -> Iterator[None]:
    """Wait until no other process is building the same PR, so that no attempt is lost."""
    STAGING_ROOT.mkdir(mode=0o700, exist_ok=True)
    with open(STAGING_ROOT / f"building-{name}.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def inputs_fingerprint(plan: BuildPlan, versions: Versions) -> str:
    """SHA-256 of everything that decides the build and the import check."""
    canonical = json.dumps({
        "recipe": dataclasses.asdict(plan.recipe), "imports": plan.imports,
        "versions": dataclasses.asdict(versions), "import_limits": repr(IMPORT_LIMITS),
        "files": [environment_dockerfile(plan.recipe, versions.before, versions.merged_at),
                  *(version_dockerfile(plan.recipe, ENVIRONMENT, commit)
                    for commit in (versions.before, versions.after))],
    }, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def build_and_import(plan: BuildPlan, versions: Versions) -> Dict[str, float]:
    """Build both versions, then import the project and pytest on the before version only.

    The after version is not checked beyond its build. Dropping a PR because it broke an import
    would hide the fault the tool should find.
    """
    images, seconds = build_versions(
        plan.recipe, versions.before, versions.after, versions.merged_at)
    lines = "; ".join(f"import {name}" for name in (*plan.imports, "pytest"))
    result = run_in_sandbox(images[BEFORE], ["python", "-c", lines], limits=IMPORT_LIMITS)
    if result.outcome is not Outcome.EXITED or result.exit_code != 0:
        detail = result.stderr.decode("utf-8", "replace")[-1500:]
        raise BuildFailure("before import", seconds, f"{result.outcome.value}: {detail}")
    return seconds


def load_attempts(path: Path, url: str) -> List[Attempt]:
    if not path.exists():
        return []
    try:
        document = json.loads(path.read_text("utf-8"))
        if document["format"] != RECORD_FORMAT or document["pr"] != url:
            raise PairError(f"{path} is not the build record of {url}")
        return list(document["attempts"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise PairError(f"cannot read the build record {path}: {error!r}") from error


def check_build(
    url: str, plan: BuildPlan, versions: Versions, results: Path, write: Writer,
    retry_failed: bool = False, builder: Builder = build_and_import,
) -> Tuple[Attempt, bool]:
    """Build one PR unless its last attempt had the same inputs. Returns it, and if it is new."""
    path, fingerprint = result_path(results, url), inputs_fingerprint(plan, versions)
    with _one_at_a_time(path.stem):
        attempts = load_attempts(path, url)
        if attempts and attempts[-1]["inputs_sha256"] == fingerprint:
            if attempts[-1]["state"] == BUILT or not retry_failed:
                return attempts[-1], False
        with build_slot():
            now = datetime.datetime.now(datetime.timezone.utc)
            attempt: Attempt = {
                "started_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "inputs_sha256": fingerprint,
                "before": versions.before, "after": versions.after,
                "python_image": plan.recipe.python_image, "imports": list(plan.imports),
            }
            try:
                attempt.update(state=BUILT, build_seconds=builder(plan, versions))
            except BuildFailure as error:
                attempt.update(state=FAILED, stage=error.stage, cause=error.detail[-1500:],
                               build_seconds=error.seconds)
            except SandboxError as error:
                attempt.update(state=FAILED, stage="sandbox", cause=str(error)[-1500:],
                               build_seconds={})
        write(path, json.dumps(
            {"format": RECORD_FORMAT, "pr": url, "attempts": [*attempts, attempt]}, indent=2) + "\n")
        return attempt, True


def run_builds(
    orion_dir: Path, results: Path, write: Writer, only: Optional[List[str]] = None,
    retry_failed: bool = False, builder: Builder = build_and_import,
    log: Callable[[str], None] = print,
) -> None:
    """Build every planned PR, or only the given ones, in order of their links."""
    plans, _ = load()
    unknown = sorted(set(only or ()) - set(plans))
    if unknown:
        raise PairError(f"no build recipe yet for {unknown}")
    for url in sorted(only or plans):
        attempt, new = check_build(url, plans[url], load_versions(orion_dir, url), results,
                                   write, retry_failed, builder)
        detail = attempt["build_seconds"] if attempt["state"] == BUILT else (
            f"{attempt['stage']}: {attempt['cause'][-1200:]}")
        log(f"{attempt['state']}{'' if new else ' (already done)'} {url} {detail}")


def summarise(
    split_file: Path, results: Path, earlier_index: Path, earlier_causes: Dict[str, str]
) -> Dict[str, Any]:
    """One line for each of the 154 PRs, and counts by split. Uses the split, never the labels."""
    plans, causes = load()
    causes = {**causes, **earlier_causes}
    earlier = {entry["pr"]: entry["attempts"][-1]
               for entry in json.loads(earlier_index.read_text("utf-8"))["prs"]}
    entries, counts = [], {}
    for pr in json.loads(split_file.read_text("utf-8"))["prs"]:
        url, side = pr["url"], pr["split"]
        attempts = load_attempts(result_path(results, url), url)
        last = attempts[-1] if attempts else earlier.get(url)
        built = last is not None and last["state"] in (BUILT, "done")
        state = BUILT if built else "not tried" if last is None else FAILED
        entry = {"pr": url, "split": side, "state": state}
        if state == FAILED:
            entry.update(stage=last["stage"], named_cause=causes.get(url, "not named yet"))
        if last is not None:
            entry["build_seconds"] = last["build_seconds"]
            entry["measured_in"] = "milestone 2" if attempts else "milestone 1"
        entries.append(entry)
        side_counts = counts.setdefault(side, {BUILT: 0, FAILED: 0, "not tried": 0, "total": 0})
        side_counts[state] += 1
        side_counts["total"] += 1
    return {"format": SUMMARY_FORMAT, "counts": counts, "prs": entries}
