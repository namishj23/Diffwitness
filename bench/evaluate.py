"""Run the frozen 20-PR sample in its recorded order, keeping every attempt.

The index file lists all 20 PRs in draw order. Each attempt records its inputs, build times and
either the paired record or the named stage and cause of failure. A PR is skipped on a later run
only if its last attempt finished with exactly the same inputs.
"""

from __future__ import annotations

import dataclasses
import datetime
import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from bench.pairs import PairError, Versions, load_versions, require_tuning, result_path
from bench.recipes import FAILURE_CAUSES, PAIR_NOTES, PLANS, PairPlan
from sandbox.client import SandboxError
from sandbox.project import HARNESS, BuildFailure, build_files, run_pair
from sandbox.results import PairedRecord, RecordError, Status

INDEX_FORMAT = "diffwitness-evaluation/1"
INDEX_NAME = "evaluation.json"
SAMPLE_SIZE = 20
DONE, FAILED = "done", "failed"

Attempt = Dict[str, Any]
Runner = Callable[[str, PairPlan, Versions], PairedRecord]
Writer = Callable[[Path, str], None]


def sampled_urls(split_file: Path) -> List[str]:
    """The sample's PR links in draw order. Fails unless there are exactly 20 tuning PRs."""
    try:
        sample = json.loads(split_file.read_text("utf-8"))["sample"]
        orders, urls = [x["draw_order"] for x in sample], [x["url"] for x in sample]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise PairError(f"cannot read the sample from {split_file}: {error!r}") from error
    if orders != list(range(1, SAMPLE_SIZE + 1)) or len(set(urls)) != SAMPLE_SIZE:
        raise PairError(f"the sample is not {SAMPLE_SIZE} different PRs in draw order")
    for url in urls:
        require_tuning(split_file, url)
    return urls


def inputs_fingerprint(plan: PairPlan, versions: Versions) -> str:
    """SHA-256 of everything that decides a result: recipe, test, commits, build files and limits."""
    decisive = dataclasses.asdict(plan)
    decisive.pop("why")  # an explanation, not an input
    canonical = json.dumps({
        "plan": decisive, "versions": dataclasses.asdict(versions),
        "build_files": build_files(plan.recipe, versions.before, versions.after,
                                   versions.merged_at, plan.test_id, plan.test_commit,
                                   plan.test_file),
        "harness": hashlib.sha256(HARNESS.read_bytes()).hexdigest(),
    }, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def run_plan(url: str, plan: PairPlan, versions: Versions) -> PairedRecord:
    return run_pair(plan.recipe, url, versions.before, versions.after, versions.merged_at,
                    plan.test_id, plan.limits, plan.test_commit, plan.test_file)


def answered(record: PairedRecord) -> bool:
    """True if all six runs gave a pass or a fail, so the project really ran on both sides."""
    statuses = record.before.statuses + record.after.statuses
    return all(status in (Status.PASS, Status.FAIL) for status in statuses)


def attempt_pair(
    url: str, plan: PairPlan, versions: Versions, runner: Runner
) -> Tuple[Attempt, Optional[PairedRecord]]:
    """Run one PR and describe the attempt. A failure is a result, not an exception."""
    now = datetime.datetime.now(datetime.timezone.utc)
    started = time.monotonic()
    attempt: Attempt = {
        "started_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs_sha256": inputs_fingerprint(plan, versions),
        "before": versions.before, "after": versions.after, "test_id": plan.test_id,
    }
    record: Optional[PairedRecord] = None
    try:
        record = runner(url, plan, versions)
    except BuildFailure as error:
        attempt.update(state=FAILED, stage=f"{error.stage} build", cause=error.detail[-1500:],
                       build_seconds=error.seconds)
    except (SandboxError, RecordError) as error:
        attempt.update(state=FAILED, stage="run", cause=str(error)[-1500:], build_seconds={})
    else:
        attempt.update(
            state=DONE, answered=answered(record),
            build_seconds={"environment": record.environment_build_seconds,
                           "before": record.before.build_seconds,
                           "after": record.after.build_seconds},
            statuses={"before": [s.value for s in record.before.statuses],
                      "after": [s.value for s in record.after.statuses]},
        )
    attempt["total_seconds"] = round(time.monotonic() - started, 1)
    return attempt, record


def load_index(path: Path, urls: List[str]) -> Dict[str, List[Attempt]]:
    """Earlier attempts by PR. Refuses an index made for another sample or order."""
    if not path.exists():
        return {url: [] for url in urls}
    try:
        document = json.loads(path.read_text("utf-8"))
        known = document["format"] == INDEX_FORMAT
        recorded = [entry["pr"] for entry in document["prs"]]
        attempts = {entry["pr"]: list(entry["attempts"]) for entry in document["prs"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise PairError(f"cannot read the evaluation index {path}: {error!r}") from error
    if not known or recorded != urls:
        raise PairError(f"{path} has another format, or was made for a different sample or order")
    return attempts


def reusable(
    attempts: List[Attempt], fingerprint: str, record_file: Path, url: str, versions: Versions
) -> bool:
    """True if the last attempt finished with the same inputs and its record is intact."""
    if not attempts or attempts[-1].get("inputs_sha256") != fingerprint:
        return False
    if attempts[-1].get("state") == FAILED:
        return True
    try:
        text = record_file.read_text("utf-8")
        record = PairedRecord.from_json(text)
    except (OSError, RecordError):
        return False
    return (record.before.pr == url
            and (record.before.commit, record.after.commit) == (versions.before, versions.after)
            and attempts[-1].get("record_sha256") == hashlib.sha256(text.encode()).hexdigest())


def summarise(attempts: Dict[str, List[Attempt]]) -> Dict[str, int]:
    """Counts from each PR's last attempt."""
    last = [entry[-1] for entry in attempts.values() if entry]
    return {
        "sampled": len(attempts),
        "attempted": len(last),
        "built_on_both_versions": sum(1 for x in last if x["state"] == DONE),
        "built_and_test_answered_on_both": sum(1 for x in last if x.get("answered") is True),
        "failed": sum(1 for x in last if x["state"] == FAILED),
    }


def evaluate(
    orion_dir: Path, split_file: Path, results: Path, write: Writer, jobs: int = 1,
    only: Optional[List[int]] = None, retry_failed: bool = False, runner: Runner = run_plan,
    log: Callable[[str], None] = print,
) -> Dict[str, int]:
    """Run every sampled PR that has no valid result yet, saving after each one."""
    urls = sampled_urls(split_file)
    missing = [url for url in urls if url not in PLANS]
    if missing:
        raise PairError(f"no recipe yet for {missing}")
    index = results / INDEX_NAME
    attempts = load_index(index, urls)
    lock = threading.Lock()

    def entry(number: int, url: str) -> Dict[str, Any]:
        described: Dict[str, Any] = {"draw_order": number, "pr": url}
        if url in PAIR_NOTES:
            described["note"] = PAIR_NOTES[url]
        if attempts[url] and attempts[url][-1]["state"] == FAILED:
            described["named_cause"] = FAILURE_CAUSES.get(url, "not named yet")
        return {**described, "attempts": attempts[url]}

    def save() -> None:
        write(index, json.dumps({
            "format": INDEX_FORMAT, "summary": summarise(attempts),
            "prs": [entry(n, url) for n, url in enumerate(urls, start=1)],
        }, indent=2) + "\n")

    def one(number: int, url: str) -> None:
        plan, versions = PLANS[url], load_versions(orion_dir, url)
        path = result_path(results, url)
        with lock:
            earlier = list(attempts[url])
        failed = bool(earlier) and earlier[-1].get("state") == FAILED
        same = reusable(earlier, inputs_fingerprint(plan, versions), path, url, versions)
        if same and not (failed and retry_failed):
            log(f"{number:2d} resumed {url}")
            return
        attempt, record = attempt_pair(url, plan, versions, runner)
        attempt["parallel_jobs"] = jobs
        with lock:
            if record is not None:
                text = record.to_json()
                write(path, text)
                attempt["record"] = path.name
                attempt["record_sha256"] = hashlib.sha256(text.encode()).hexdigest()
            attempts[url].append(attempt)
            save()
        outcome = attempt.get("statuses") or f"{attempt['stage']}: {attempt['cause'][-300:]}"
        log(f"{number:2d} {attempt['state']} {attempt['total_seconds']} s {url} "
            f"{attempt['build_seconds']} {outcome}")

    chosen = [(n, url) for n, url in enumerate(urls, start=1) if only is None or n in only]
    with ThreadPoolExecutor(jobs) as pool:
        for future in [pool.submit(one, n, url) for n, url in chosen]:
            future.result()
    save()  # also refreshes notes and named causes when everything was resumed
    return summarise(attempts)
