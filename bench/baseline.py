"""Run the single-prompt baseline on the tuning PRs, and score it afterwards (DECISIONS.md D38).

Two separate steps. The first asks the model and saves every answer without reading a label. The
second reads the saved answers and the labels, and makes no calls.
"""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from bench.builds import BUILT
from bench.pairs import PairError, load_record, require_tuning
from bench.regbench import Label
from bench.score import score_runs
from bench.split import TUNING
from reviewer.inputs import ReviewInput
from reviewer.model import MODEL, ModelClient, build_request, most_it_could_cost
from reviewer.single_prompt import SCHEMA, SYSTEM, build_prompt, review

ANSWERS_FORMAT, SCORE_FORMAT = "diffwitness-baseline/1", "diffwitness-score/1"
RUNS = 3
WORKERS = 4

Writer = Callable[[Path, str], None]


def tuning_urls(split_file: Path) -> List[str]:
    """The tuning PRs, in order of their links. The order says nothing about their labels."""
    prs = json.loads(split_file.read_text("utf-8"))["prs"]
    return sorted(pr["url"] for pr in prs if pr["split"] == TUNING)


def load_input(orion_dir: Path, split_file: Path, url: str) -> ReviewInput:
    """The five permitted fields of one tuning PR, and nothing else from its record."""
    require_tuning(split_file, url)
    record = load_record(orion_dir, url)
    return ReviewInput(title=record["title"], description=record["description"] or "",
                       diff=record["diff"], before=record["pre_commit"],
                       after=record["post_commit"])


def prompt_sha256() -> str:
    """Identifies the experiment: the fixed prompt and the answer format."""
    return hashlib.sha256(json.dumps([SYSTEM, SCHEMA], sort_keys=True).encode()).hexdigest()


def most_it_could_cost_in_all(orion_dir: Path, split_file: Path, runs: int) -> Tuple[int, float]:
    """How many calls a run from scratch makes, and the sum of their highest possible costs."""
    inputs = [load_input(orion_dir, split_file, url) for url in tuning_urls(split_file)]
    once = sum(most_it_could_cost(build_request(SYSTEM, build_prompt(pr), SCHEMA)) for pr in inputs)
    return runs * len(inputs), runs * once


def run_baseline(
    orion_dir: Path, split_file: Path, out: Path, model: ModelClient, write: Writer,
    runs: int = RUNS, log: Callable[[str], None] = print,
) -> None:
    """Ask about every tuning PR in every run, then save all answers in one file.

    If a call fails or the cap is reached, no file is written. The replies received so far are in
    the model client's cache, so the next attempt continues without paying for them again.
    """
    urls = tuning_urls(split_file)
    inputs = {url: load_input(orion_dir, split_file, url) for url in urls}

    def one(job: Any) -> Dict[str, Any]:
        run, url = job
        result = review(inputs[url], model, run)
        reply = result.reply
        log(f"run {run} {url} answered={result.flagged is not None} "
            f"rupees={reply.rupees if reply else 0:.3f}{' (saved)' if reply and reply.from_cache else ''}")
        return {
            "pr": url, "run": run, "flagged": result.flagged, "reason": result.reason,
            "problem": result.problem, "request_sha256": reply.request_sha256 if reply else None,
            "input_tokens": reply.usage.get("input_tokens") if reply else 0,
            "output_tokens": reply.usage.get("output_tokens") if reply else 0,
            "rupees": round(reply.rupees, 6) if reply else 0.0,
        }

    jobs = [(run, url) for run in range(1, runs + 1) for url in urls]
    pool = ThreadPoolExecutor(WORKERS)
    try:
        answers = list(pool.map(one, jobs))
    finally:
        pool.shutdown(cancel_futures=True)
    write(out, json.dumps({
        "format": ANSWERS_FORMAT, "model": MODEL, "prompt_sha256": prompt_sha256(), "runs": runs,
        "total_rupees": round(sum(answer["rupees"] for answer in answers), 4),
        "answers": answers,
    }, indent=2) + "\n")


def score_baseline(
    answers_file: Path, split_file: Path, builds_file: Optional[Path]
) -> Dict[str, Any]:
    """Join the saved answers with the labels. Also scores the PRs that build, if known."""
    text = answers_file.read_text("utf-8")
    document = json.loads(text)
    if document.get("format") != ANSWERS_FORMAT:
        raise PairError(f"{answers_file} does not hold baseline answers")
    runs = list(range(1, document["runs"] + 1))
    if sorted({answer["run"] for answer in document["answers"]}) != runs:
        raise PairError(f"{answers_file} does not hold exactly the runs {runs}")
    labels = {pr["url"]: Label(pr["label"])
              for pr in json.loads(split_file.read_text("utf-8"))["prs"] if pr["split"] == TUNING}

    def score(wanted: Dict[str, Label]) -> Dict[str, Any]:
        return score_runs(wanted, {
            run: [(x["pr"], x["flagged"]) for x in document["answers"]
                  if x["run"] == run and (x["pr"] in wanted or x["pr"] not in labels)]
            for run in runs})

    result = {"format": SCORE_FORMAT, "answers_sha256": hashlib.sha256(text.encode()).hexdigest(),
              "model": document["model"], "total_rupees": document["total_rupees"],
              "all_tuning_prs": score(labels)}
    if builds_file is not None and builds_file.exists():
        built = {pr["pr"] for pr in json.loads(builds_file.read_text("utf-8"))["prs"]
                 if pr["state"] == BUILT}
        result["tuning_prs_that_build"] = score({u: x for u, x in labels.items() if u in built})
    return result
