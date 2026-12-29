"""Seeded RegBench-Py split and the milestone 1 sample.

Follows the user's HAND sampling rules in bench/SAMPLING.md. The rules leave three choices to
the implementation; they are made here and documented there:

- Generator: Python's random.Random(seed), using only its random() method, because Python
  guarantees that method's sequence for a given seed across versions; shuffle() and sample()
  carry no such guarantee. An index below n is floor(random() * n).
- Repository order: repositories sorted by canonical identity (lower-cased GitHub full name,
  then GitHub ID), then put in seeded order by a Fisher-Yates shuffle with seed 42.
- Tuning search: walk the seeded order and take each repository unless taking it would make
  the exact tuning counts unreachable with the repositories after it. Among all exact splits,
  this picks the one that takes a repository at the first position where splits differ, so ties
  are always resolved in favour of the repository earlier in the seeded order.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from typing import Dict, FrozenSet, Iterable, List, Mapping, Sequence, Set, Tuple, TypeVar

from bench.identity import IdentityError, RepositoryIdentity
from bench.regbench import (
    LABEL_BY_FOLDER,
    ORION_PINNED_REVISION,
    ORION_REPOSITORY_URL,
    BenchmarkPR,
    Label,
)

SPLIT_FORMAT = "diffwitness-regbench-split/1"
SEED = 42
TUNING = "tuning"
FINAL = "final"

T = TypeVar("T")


class SplitError(Exception):
    """The inputs cannot be split the way the sampling rules require."""


class InfeasibleSplitError(SplitError):
    """No set of whole repositories gives exactly the tuning counts."""


@dataclass(frozen=True)
class LabelCounts:
    """Number of regression and clean PRs."""

    regression: int
    clean: int

    @property
    def total(self) -> int:
        return self.regression + self.clean

    def fits_within(self, other: LabelCounts) -> bool:
        return self.regression <= other.regression and self.clean <= other.clean

    def minus(self, other: LabelCounts) -> LabelCounts:
        return LabelCounts(self.regression - other.regression, self.clean - other.clean)

    @classmethod
    def of(cls, prs: Iterable[BenchmarkPR]) -> LabelCounts:
        labels = [pr.label for pr in prs]
        return cls(labels.count(Label.REGRESSION), labels.count(Label.CLEAN))


TUNING_TARGET = LabelCounts(regression=20, clean=20)
SAMPLE_TARGET = LabelCounts(regression=10, clean=10)


@dataclass(frozen=True)
class Repository:
    """One canonical repository and all of its benchmark PRs, sorted by PR number."""

    identity: RepositoryIdentity
    prs: Tuple[BenchmarkPR, ...]

    @property
    def counts(self) -> LabelCounts:
        return LabelCounts.of(self.prs)


@dataclass(frozen=True)
class Split:
    """A finished split: repositories in seeded order, the tuning set and the drawn sample."""

    seed: int
    seeded_order: Tuple[Repository, ...]
    tuning_ids: FrozenSet[int]
    sample: Tuple[BenchmarkPR, ...]
    input_sha256: str

    def side_of(self, repository: Repository) -> str:
        return TUNING if repository.identity.github_id in self.tuning_ids else FINAL

    def repositories(self, side: str) -> List[Repository]:
        """Repositories on one side, in canonical (sorted) order."""
        chosen = [r for r in self.seeded_order if self.side_of(r) == side]
        return sorted(chosen, key=lambda r: r.identity.sort_key)

    def prs(self, side: str) -> List[BenchmarkPR]:
        return [pr for repository in self.repositories(side) for pr in repository.prs]

    def identity_of(self, pr: BenchmarkPR) -> RepositoryIdentity:
        for repository in self.seeded_order:
            if pr in repository.prs:
                return repository.identity
        raise SplitError(f"PR is not part of this split: {pr.url}")


def index_below(rng: random.Random, n: int) -> int:
    """A uniform index in [0, n) computed from rng.random() alone."""
    if n <= 0:
        raise ValueError(f"n must be positive, got {n}")
    return min(int(rng.random() * n), n - 1)


def seeded_shuffle(items: Sequence[T], seed: int) -> List[T]:
    """Fisher-Yates shuffle driven only by random.Random(seed).random()."""
    rng = random.Random(seed)
    order = list(items)
    for i in range(len(order) - 1, 0, -1):
        j = index_below(rng, i + 1)
        order[i], order[j] = order[j], order[i]
    return order


def draw_without_replacement(candidates: Sequence[T], k: int, rng: random.Random) -> List[T]:
    """Draw k items in draw order (partial Fisher-Yates), using only rng.random()."""
    if not 0 <= k <= len(candidates):
        raise SplitError(f"cannot draw {k} items from {len(candidates)} candidates")
    pool = list(candidates)
    for i in range(k):
        j = i + index_below(rng, len(pool) - i)
        pool[i], pool[j] = pool[j], pool[i]
    return pool[:k]


def group_by_repository(
    prs: Iterable[BenchmarkPR], identities: Mapping[str, RepositoryIdentity]
) -> List[Repository]:
    """Group PRs by canonical repository and return the groups in canonical order."""
    members: Dict[int, List[BenchmarkPR]] = {}
    identity_by_id: Dict[int, RepositoryIdentity] = {}
    for pr in prs:
        identity = identities.get(pr.url_repository)
        if identity is None:
            raise IdentityError(f"no canonical identity for {pr.url_repository} ({pr.url})")
        known = identity_by_id.setdefault(identity.github_id, identity)
        if known != identity:
            raise IdentityError(f"GitHub ID {identity.github_id} has two different identities")
        members.setdefault(identity.github_id, []).append(pr)
    repositories: List[Repository] = []
    for github_id, group in members.items():
        ordered = sorted(group, key=lambda pr: (pr.number, pr.url))
        numbers = [pr.number for pr in ordered]
        duplicates = sorted({n for n in numbers if numbers.count(n) > 1})
        if duplicates:
            name = identity_by_id[github_id].full_name
            raise SplitError(f"{name} lists PR numbers more than once: {duplicates}")
        repositories.append(Repository(identity_by_id[github_id], tuple(ordered)))
    return sorted(repositories, key=lambda r: r.identity.sort_key)


def _infeasible_message(
    order: Sequence[Repository], target: LabelCounts, reachable: Set[Tuple[int, int]]
) -> str:
    totals = LabelCounts.of(pr for repository in order for pr in repository.prs)
    closest = sorted(
        reachable,
        key=lambda point: (
            max(abs(point[0] - target.regression), abs(point[1] - target.clean)),
            -point[0] - point[1],
            point,
        ),
    )[:5]
    shown = ", ".join(f"{r} regression + {c} clean" for r, c in closest)
    return (
        f"no set of whole repositories gives exactly {target.regression} regression and "
        f"{target.clean} clean PRs. {len(order)} repositories hold {totals.regression} "
        f"regression and {totals.clean} clean PRs. Closest reachable tuning counts: {shown}."
    )


def select_tuning(order: Sequence[Repository], target: LabelCounts) -> Tuple[bool, ...]:
    """Choose whole repositories, in seeded order, that sum exactly to target.

    reachable[i] holds every (regression, clean) total that some subset of order[i:] reaches
    without passing the target. Walking the order, a repository is taken whenever the rest of
    the target is still reachable after taking it; otherwise it is skipped, which is always
    possible because the current remainder is reachable from that position. If the target is
    not reachable from the start, no exact split exists, and that is proven, not guessed.
    """
    if target.regression < 0 or target.clean < 0:
        raise SplitError(f"tuning target must not be negative: {target}")
    n = len(order)
    reachable: List[Set[Tuple[int, int]]] = [set() for _ in range(n + 1)]
    reachable[n] = {(0, 0)}
    for i in range(n - 1, -1, -1):
        counts = order[i].counts
        current = set(reachable[i + 1])
        for regression, clean in reachable[i + 1]:
            candidate = (regression + counts.regression, clean + counts.clean)
            if candidate[0] <= target.regression and candidate[1] <= target.clean:
                current.add(candidate)
        reachable[i] = current
    if (target.regression, target.clean) not in reachable[0]:
        raise InfeasibleSplitError(_infeasible_message(order, target, reachable[0]))

    take: List[bool] = []
    need = (target.regression, target.clean)
    for i, repository in enumerate(order):
        counts = repository.counts
        rest = (need[0] - counts.regression, need[1] - counts.clean)
        if rest[0] >= 0 and rest[1] >= 0 and rest in reachable[i + 1]:
            take.append(True)
            need = rest
        else:
            take.append(False)
    if need != (0, 0):
        raise SplitError(f"internal error: search ended {need} short of the target")
    return tuple(take)


def input_fingerprint(repositories: Sequence[Repository]) -> str:
    """SHA-256 of the split's inputs: identities, PR links, numbers and labels."""
    canonical = [
        [
            repository.identity.github_id,
            repository.identity.full_name,
            [[pr.url, pr.number, pr.label.value] for pr in repository.prs],
        ]
        for repository in sorted(repositories, key=lambda r: r.identity.sort_key)
    ]
    encoded = json.dumps(canonical, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def check_split(
    split: Split, all_prs: Sequence[BenchmarkPR], tuning: LabelCounts, sample: LabelCounts
) -> None:
    """Re-check every rule on a finished split. Raises SplitError on any violation."""
    tuning_repos = {r.identity.github_id for r in split.repositories(TUNING)}
    final_repos = {r.identity.github_id for r in split.repositories(FINAL)}
    if tuning_repos & final_repos:
        raise SplitError(f"repositories on both sides: {sorted(tuning_repos & final_repos)}")
    if len(tuning_repos) + len(final_repos) != len(split.seeded_order):
        raise SplitError("a repository is missing from both sides")
    tuning_prs, final_prs = split.prs(TUNING), split.prs(FINAL)
    placed = [pr.url for pr in tuning_prs + final_prs]
    if len(placed) != len(set(placed)):
        raise SplitError("a PR appears more than once")
    if sorted(placed) != sorted(pr.url for pr in all_prs):
        raise SplitError("the split does not place every input PR exactly once")
    if LabelCounts.of(tuning_prs) != tuning:
        raise SplitError(f"tuning has {LabelCounts.of(tuning_prs)}, expected {tuning}")
    if LabelCounts.of(final_prs) != LabelCounts.of(all_prs).minus(tuning):
        raise SplitError("final test is not every PR outside tuning")
    sample_urls = [pr.url for pr in split.sample]
    if len(sample_urls) != len(set(sample_urls)):
        raise SplitError("the sample draws a PR twice")
    if not set(sample_urls) <= {pr.url for pr in tuning_prs}:
        raise SplitError("the sample contains a PR outside tuning")
    if LabelCounts.of(split.sample) != sample:
        raise SplitError(f"sample has {LabelCounts.of(split.sample)}, expected {sample}")


def build_split(
    prs: Sequence[BenchmarkPR],
    identities: Mapping[str, RepositoryIdentity],
    seed: int = SEED,
    tuning_target: LabelCounts = TUNING_TARGET,
    sample_target: LabelCounts = SAMPLE_TARGET,
) -> Split:
    """Split the benchmark by whole repositories and draw the sample from tuning."""
    all_prs = list(prs)
    if not all_prs:
        raise SplitError("no PRs to split")
    if min(sample_target.regression, sample_target.clean) < 0:
        raise SplitError(f"sample target must not be negative: {sample_target}")
    if not sample_target.fits_within(tuning_target):
        raise SplitError(f"sample {sample_target} is larger than tuning {tuning_target}")
    totals = LabelCounts.of(all_prs)
    if not tuning_target.fits_within(totals):
        raise InfeasibleSplitError(
            f"tuning needs {tuning_target.regression} regression and {tuning_target.clean} "
            f"clean PRs, but the input has only {totals.regression} and {totals.clean}"
        )

    repositories = group_by_repository(all_prs, identities)
    order = tuple(seeded_shuffle(repositories, seed))
    take = select_tuning(order, tuning_target)
    tuning_ids = frozenset(r.identity.github_id for r, taken in zip(order, take) if taken)

    candidates = sorted(
        (
            (repository.identity.sort_key, pr.number, pr)
            for repository in repositories
            if repository.identity.github_id in tuning_ids
            for pr in repository.prs
        ),
        key=lambda item: (item[0], item[1]),
    )
    ordered = [pr for _, _, pr in candidates]
    draw_rng = random.Random(seed)  # rule 5: a separate stream, seeded 42 again
    regression = draw_without_replacement(
        [pr for pr in ordered if pr.label is Label.REGRESSION], sample_target.regression, draw_rng
    )
    clean = draw_without_replacement(
        [pr for pr in ordered if pr.label is Label.CLEAN], sample_target.clean, draw_rng
    )
    split = Split(
        seed=seed,
        seeded_order=order,
        tuning_ids=tuning_ids,
        sample=tuple(regression + clean),
        input_sha256=input_fingerprint(repositories),
    )
    check_split(split, all_prs, tuning_target, sample_target)
    return split


def _counts_json(prs: Sequence[BenchmarkPR], repositories: int) -> Dict[str, int]:
    counts = LabelCounts.of(prs)
    return {
        "regression": counts.regression,
        "clean": counts.clean,
        "total": counts.total,
        "repositories": repositories,
    }


def split_to_json(split: Split) -> Dict[str, object]:
    """The committed split file. Holds PR links, labels and our split; no ORION content."""
    all_repositories = sorted(split.seeded_order, key=lambda r: r.identity.sort_key)
    return {
        "format": SPLIT_FORMAT,
        "purpose": (
            "Evaluation only. This file holds benchmark labels. Never give it, or any label, "
            "folder name, PR number, URL or comment from it, to the reviewer."
        ),
        "source": {
            "dataset": "RegBench-Py",
            "repository": ORION_REPOSITORY_URL,
            "revision": ORION_PINNED_REVISION,
            "label_by_folder": {
                f"dataset/{folder}": LABEL_BY_FOLDER[folder].value
                for folder in sorted(LABEL_BY_FOLDER)
            },
        },
        "procedure": {
            "rules": "bench/SAMPLING.md",
            "seed": split.seed,
            "generator": "Python random.Random(seed); only random() is used; index = floor(random() * n)",
            "repository_order": "canonical order (lower-cased GitHub full name, then GitHub ID), then Fisher-Yates shuffle",
            "tuning_selection": "take each repository in seeded order unless the exact tuning counts would become unreachable",
            "sample_draw": "new random.Random(seed); tuning PRs sorted by canonical repository and PR number; 10 regression drawn first, then 10 clean, by partial Fisher-Yates",
        },
        "input_sha256": split.input_sha256,
        "counts": {
            "all": _counts_json([pr for r in all_repositories for pr in r.prs], len(all_repositories)),
            TUNING: _counts_json(split.prs(TUNING), len(split.repositories(TUNING))),
            FINAL: _counts_json(split.prs(FINAL), len(split.repositories(FINAL))),
            "sample": _counts_json(
                list(split.sample), len({split.identity_of(pr).github_id for pr in split.sample})
            ),
        },
        "repositories": [
            {
                "seeded_position": position,
                "repository": repository.identity.full_name,
                "github_id": repository.identity.github_id,
                "split": split.side_of(repository),
                "regression": repository.counts.regression,
                "clean": repository.counts.clean,
            }
            for position, repository in enumerate(split.seeded_order, start=1)
        ],
        "prs": [
            {
                "url": pr.url,
                "repository": repository.identity.full_name,
                "number": pr.number,
                "label": pr.label.value,
                "split": split.side_of(repository),
            }
            for repository in all_repositories
            for pr in repository.prs
        ],
        "sample": [
            {
                "draw_order": position,
                "url": pr.url,
                "repository": split.identity_of(pr).full_name,
                "number": pr.number,
                "label": pr.label.value,
            }
            for position, pr in enumerate(split.sample, start=1)
        ],
    }


def render_json(document: Mapping[str, object]) -> str:
    """Deterministic JSON text: fixed key order, two-space indent, final newline."""
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"
