"""Command line for the benchmark split.

    python3 -m bench resolve-repositories   # once: freeze canonical repository identities
    python3 -m bench split                  # write bench/data/split.json
    python3 -m bench split --check          # regenerate in memory; exit 1 if the file differs
    python3 -m bench pair PR_URL            # run one tuning PR's test on both versions (Docker)
    python3 -m bench evaluate               # run or resume the 20 sampled PRs (Docker)
    python3 -m bench regression             # run the known regression's test (Docker)
    python3 -m bench builds [PR_URL ...]    # check which planned PRs build (Docker)
    python3 -m bench builds --check-source  # confirm that images hold the PRs' own code (Docker)
    python3 -m bench builds --summary       # write the list of all 154 PRs and their state
    uv run python -m bench baseline         # ask the model about the 40 tuning PRs (costs money)
    uv run python -m bench baseline --dry-run   # show what it could cost, and send nothing
    python3 -m bench score                  # score the saved baseline answers (free)

Exit codes: 0 success, 1 --check found a difference, 2 usage error, 3 bad input data,
4 no exact split exists (stop for the user's decision, rule 3), 5 paid calls stopped early.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from bench.builds import check_sources, run_builds, summarise
from bench.evaluate import INDEX_NAME, evaluate
from bench.identity import (
    IdentityError,
    RepositoryIdentity,
    identities_from_json,
    identities_to_json,
    resolve,
)
from bench.pairs import PairError, result_path, run_planned_pair, run_regression, unused_path
from bench.recipes import FAILURE_CAUSES, REGRESSION
from bench.regbench import DatasetError, Label, load_prs, verify_checkout
from bench.score import ScoreError
from bench.split import (
    FINAL,
    SEED,
    TUNING,
    InfeasibleSplitError,
    SplitError,
    build_split,
    render_json,
    split_to_json,
)
from sandbox.client import SandboxError
from sandbox.results import RecordError

DEFAULT_ORION = Path("external/ORION")
DEFAULT_REPOSITORIES = Path("bench/data/repositories.json")
DEFAULT_SPLIT = Path("bench/data/split.json")
DEFAULT_RESULTS = Path("bench/results/milestone1")
DEFAULT_BUILDS = Path("bench/results/milestone2/builds")
BUILD_SUMMARY = "builds.json"  # beside the folder of build records
SOURCE_CHECK = "source-check.json"
# One log for the whole project, and no option to change it: another folder would be another cap.
DEFAULT_CALLS = Path("bench/results/model-calls")
DEFAULT_ANSWERS = Path("bench/results/milestone2/baseline.json")
DEFAULT_SCORE = Path("bench/results/milestone2/baseline-score.json")

EXIT_OK, EXIT_DIFFERS, EXIT_BAD_INPUT, EXIT_INFEASIBLE, EXIT_STOPPED = 0, 1, 3, 4, 5


def write_atomically(path: Path, text: str) -> None:
    """Write text to path through a temporary file in the same folder, then rename it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def load_identity_file(path: Path) -> Dict[str, RepositoryIdentity]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise IdentityError(f"cannot read identity file {path}: {error}") from error
    return identities_from_json(document)


def _resolve_repositories(args: argparse.Namespace) -> int:
    verify_checkout(args.orion)
    prs = load_prs(args.orion)
    table = resolve(pr.url_repository for pr in prs)
    write_atomically(args.out, render_json(identities_to_json(table, args.resolved_on)))
    renamed = [f"{name} -> {table[name].full_name}" for name in sorted(table)
               if name != table[name].full_name.lower()]
    distinct = len({identity.github_id for identity in table.values()})
    print(f"{len(table)} URL repositories resolved to {distinct} canonical repositories")
    print(f"renamed or transferred: {len(renamed)}")
    for line in renamed:
        print(f"  {line}")
    print(f"wrote {args.out}")
    return EXIT_OK


def _split(args: argparse.Namespace) -> int:
    verify_checkout(args.orion)
    prs = load_prs(args.orion)
    identities = load_identity_file(args.repositories)
    in_dataset = {pr.url_repository for pr in prs}
    extra = sorted(set(identities) - in_dataset)
    if extra:
        raise IdentityError(f"identity file lists repositories not in the dataset: {extra}")
    split = build_split(prs, identities, seed=args.seed)
    text = render_json(split_to_json(split))
    if args.check:
        try:
            existing = args.out.read_text(encoding="utf-8")
        except OSError as error:
            print(f"cannot read {args.out}: {error}", file=sys.stderr)
            return EXIT_DIFFERS
        if existing != text:
            print(f"{args.out} differs from a fresh run", file=sys.stderr)
            return EXIT_DIFFERS
        print(f"{args.out} matches a fresh run byte for byte")
        return EXIT_OK
    write_atomically(args.out, text)
    for side in (TUNING, FINAL):
        side_prs = split.prs(side)
        regression = sum(1 for pr in side_prs if pr.label is Label.REGRESSION)
        print(
            f"{side}: {regression} regression + {len(side_prs) - regression} clean = "
            f"{len(side_prs)} PRs in {len(split.repositories(side))} repositories"
        )
    print(f"sample: {len(split.sample)} PRs; wrote {args.out}")
    return EXIT_OK


def _pair(args: argparse.Namespace) -> int:
    verify_checkout(args.orion)
    record = run_planned_pair(args.orion, args.split, args.pr)
    path = unused_path(result_path(args.results, args.pr))
    write_atomically(path, record.to_json())
    print(f"built: environment {record.environment_build_seconds} s, before "
          f"{record.before.build_seconds} s, after {record.after.build_seconds} s")
    for version in (record.before, record.after):
        for run in version.runs:
            print(f"{version.side} run {run.number}: {run.status.value} in {run.seconds} s "
                  f"(test {run.test_seconds} s) {run.detail}".rstrip())
    print(f"wrote {path}")
    return EXIT_OK


def _regression(args: argparse.Namespace) -> int:
    verify_checkout(args.orion)
    pr, fixed = run_regression(args.orion, args.split, REGRESSION)
    stem = f"regression-{result_path(args.results, REGRESSION.pr).stem}"
    for record, suffix in ((pr, ""), (fixed, "-fixed")):
        path = unused_path(args.results / f"{stem}{suffix}.json")
        write_atomically(path, record.to_json())
        print(f"wrote {path}")
    print(f"{REGRESSION.pr}\n{REGRESSION.plan.test_id} from fix {REGRESSION.fix_commit}")
    for name, version in (("before", pr.before), ("after", pr.after), ("fixed", fixed.after)):
        runs = ", ".join(f"{r.status.value} {r.seconds} s" for r in version.runs)
        print(f"{name:6s} {version.commit[:12]}: {runs} {version.runs[0].detail[:300]}".rstrip())
    return EXIT_OK


def _evaluate(args: argparse.Namespace) -> int:
    verify_checkout(args.orion)
    summary = evaluate(args.orion, args.split, args.results, write_atomically, args.jobs,
                       args.only, args.retry_failed)
    print(json.dumps(summary))
    return EXIT_OK


def _builds(args: argparse.Namespace) -> int:
    verify_checkout(args.orion)
    if args.check_source:
        sources = check_sources(args.orion, args.results)
        write_atomically(args.results.parent / SOURCE_CHECK, json.dumps(sources, indent=2) + "\n")
        return EXIT_OK if all(pr["own_source"] for pr in sources["prs"]) else EXIT_DIFFERS
    if not args.summary:
        run_builds(args.orion, args.results, write_atomically, args.prs or None,
                   args.retry_failed)
        return EXIT_OK
    summary = summarise(args.split, args.results, DEFAULT_RESULTS / INDEX_NAME, FAILURE_CAUSES)
    path = args.results.parent / BUILD_SUMMARY
    write_atomically(path, json.dumps(summary, indent=2) + "\n")
    print(f"{json.dumps(summary['counts'])}\nwrote {path}")
    return EXIT_OK


def _baseline(args: argparse.Namespace) -> int:
    # Imported here because only this command needs the SDK, and with it a newer Python.
    from bench.baseline import most_it_could_cost_in_all, run_baseline
    from reviewer.model import CallLogError, ModelCallError, ModelClient, SpendingCapReached

    verify_checkout(args.orion)
    if args.dry_run:
        calls, rupees = most_it_could_cost_in_all(args.orion, args.split, args.runs)
        print(f"{calls} calls that could cost at most {rupees:.2f} rupees together; nothing was sent")
        return EXIT_OK
    try:
        with ModelClient(DEFAULT_CALLS) as model:
            before = model.spent_rupees
            try:
                run_baseline(args.orion, args.split, args.out, model, write_atomically, args.runs)
            finally:
                print(f"spent now {model.spent_rupees - before:.2f} rupees, in the whole project "
                      f"{model.spent_rupees:.2f} of {model.cap_rupees:.0f}")
    except (CallLogError, ModelCallError, SpendingCapReached) as error:
        print(f"stopped: {type(error).__name__}: {error}\nThe replies so far are saved. Run the "
              "same command again to continue.", file=sys.stderr)
        return EXIT_STOPPED
    print(f"wrote {args.out}")
    return EXIT_OK


def _score(args: argparse.Namespace) -> int:
    from bench.baseline import score_baseline

    result = score_baseline(args.answers, args.split, DEFAULT_BUILDS.parent / BUILD_SUMMARY)
    write_atomically(args.out, json.dumps(result, indent=2) + "\n")
    for name in ("all_tuning_prs", "tuning_prs_that_build"):
        for run in result.get(name, {"runs": []})["runs"]:
            values = " ".join(f"{key}={'undefined' if run[key] is None else format(run[key], '.3f')}"
                              for key in ("precision", "recall", "f1"))
            print(f"{name} run {run['run']}: TP={run['true_positives']} FP={run['false_positives']} "
                  f"FN={run['false_negatives']} TN={run['true_negatives']} {values}")
    print(f"wrote {args.out}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python3 -m bench", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    resolve_cmd = commands.add_parser(
        "resolve-repositories", help="resolve canonical GitHub identities and freeze them"
    )
    resolve_cmd.add_argument("--orion", type=Path, default=DEFAULT_ORION)
    resolve_cmd.add_argument("--out", type=Path, default=DEFAULT_REPOSITORIES)
    resolve_cmd.add_argument(
        "--resolved-on",
        default=datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
        help="UTC date recorded in the identity file (default: today in UTC)",
    )
    resolve_cmd.set_defaults(handler=_resolve_repositories)

    split_cmd = commands.add_parser("split", help="build the split and the sample")
    split_cmd.add_argument("--orion", type=Path, default=DEFAULT_ORION)
    split_cmd.add_argument("--repositories", type=Path, default=DEFAULT_REPOSITORIES)
    split_cmd.add_argument("--out", type=Path, default=DEFAULT_SPLIT)
    split_cmd.add_argument("--seed", type=int, default=SEED)
    split_cmd.add_argument(
        "--check", action="store_true", help="compare a fresh run with --out; write nothing"
    )
    split_cmd.set_defaults(handler=_split)

    pair_cmd = commands.add_parser("pair", help="run one tuning PR's test on both versions")
    pair_cmd.add_argument("pr", help="pull request URL")
    pair_cmd.add_argument("--orion", type=Path, default=DEFAULT_ORION)
    pair_cmd.add_argument("--split", type=Path, default=DEFAULT_SPLIT)
    pair_cmd.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    pair_cmd.set_defaults(handler=_pair)

    evaluate_cmd = commands.add_parser("evaluate", help="run or resume the 20 sampled PRs")
    evaluate_cmd.add_argument("--orion", type=Path, default=DEFAULT_ORION)
    evaluate_cmd.add_argument("--split", type=Path, default=DEFAULT_SPLIT)
    evaluate_cmd.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    evaluate_cmd.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    evaluate_cmd.add_argument("--only", type=int, nargs="+", metavar="DRAW_ORDER")
    evaluate_cmd.add_argument("--retry-failed", action="store_true")
    evaluate_cmd.set_defaults(handler=_evaluate)

    regression_cmd = commands.add_parser("regression", help="run the known regression's test")
    regression_cmd.add_argument("--orion", type=Path, default=DEFAULT_ORION)
    regression_cmd.add_argument("--split", type=Path, default=DEFAULT_SPLIT)
    regression_cmd.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    regression_cmd.set_defaults(handler=_regression)

    builds_cmd = commands.add_parser("builds", help="check which PRs build on both versions")
    builds_cmd.add_argument("prs", nargs="*", help="PR links (default: every planned PR)")
    what = builds_cmd.add_mutually_exclusive_group()
    what.add_argument("--summary", action="store_true", help="only write the list")
    what.add_argument("--check-source", action="store_true",
                      help="only check where built images load the project from")
    builds_cmd.add_argument("--retry-failed", action="store_true")
    builds_cmd.add_argument("--orion", type=Path, default=DEFAULT_ORION)
    builds_cmd.add_argument("--split", type=Path, default=DEFAULT_SPLIT)
    builds_cmd.add_argument("--results", type=Path, default=DEFAULT_BUILDS)
    builds_cmd.set_defaults(handler=_builds)

    baseline_cmd = commands.add_parser("baseline", help="run the single-prompt baseline (paid)")
    baseline_cmd.add_argument("--dry-run", action="store_true", help="send nothing; show the cost")
    baseline_cmd.add_argument("--runs", type=int, choices=range(1, 4), default=3)
    baseline_cmd.add_argument("--orion", type=Path, default=DEFAULT_ORION)
    baseline_cmd.add_argument("--split", type=Path, default=DEFAULT_SPLIT)
    baseline_cmd.add_argument("--out", type=Path, default=DEFAULT_ANSWERS)
    baseline_cmd.set_defaults(handler=_baseline)

    score_cmd = commands.add_parser("score", help="score the saved baseline answers")
    score_cmd.add_argument("--answers", type=Path, default=DEFAULT_ANSWERS)
    score_cmd.add_argument("--split", type=Path, default=DEFAULT_SPLIT)
    score_cmd.add_argument("--out", type=Path, default=DEFAULT_SCORE)
    score_cmd.set_defaults(handler=_score)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        return int(args.handler(args))
    except InfeasibleSplitError as error:
        print(f"no exact split: {error}", file=sys.stderr)
        return EXIT_INFEASIBLE
    except (DatasetError, IdentityError, SplitError, PairError, RecordError, SandboxError,
            ScoreError) as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_BAD_INPUT


def run() -> None:
    sys.exit(main())


__all__: List[str] = ["main", "run", "build_parser", "write_atomically"]
