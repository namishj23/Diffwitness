"""Score a reviewer's answers against the benchmark labels. The rules are in DECISIONS.md D37."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any, Dict, Iterable, Mapping, Optional, Tuple

from bench.regbench import Label

Z95 = 1.959963984540054  # standard normal quantile for a 95% range
METRICS = ("precision", "recall", "f1")


class ScoreError(Exception):
    """The answers cannot be scored, for example because some are missing."""


def _ratio(top: int, bottom: int) -> Optional[float]:
    return top / bottom if bottom else None


@dataclass(frozen=True)
class Counts:
    """The four counts. Positive means "this PR caused a regression"."""

    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives: int

    @property
    def precision(self) -> Optional[float]:
        return _ratio(self.true_positives, self.true_positives + self.false_positives)

    @property
    def recall(self) -> Optional[float]:
        return _ratio(self.true_positives, self.true_positives + self.false_negatives)

    @property
    def f1(self) -> Optional[float]:
        return _ratio(2 * self.true_positives,
                      2 * self.true_positives + self.false_positives + self.false_negatives)


def count(labels: Mapping[str, Label], answers: Iterable[Tuple[str, Optional[bool]]]) -> Counts:
    """Count one run. None means no usable answer, which counts as not flagged.

    Refuses a run that does not have exactly one answer for every labelled PR.
    """
    answers = list(answers)
    repeated = sorted(pr for pr, times in Counter(pr for pr, _ in answers).items() if times > 1)
    missing, unknown = (sorted(set(labels) - {pr for pr, _ in answers}),
                        sorted({pr for pr, _ in answers} - set(labels)))
    if not labels or repeated or missing or unknown:
        raise ScoreError(f"not one answer per PR: {len(labels)} labels, missing {missing}, "
                         f"unknown {unknown}, repeated {repeated}")
    unclear = sorted(pr for pr, label in labels.items() if not isinstance(label, Label))
    if unclear:
        raise ScoreError(f"not a benchmark label: {unclear}")
    wrong = [pr for pr, flagged in answers if flagged is not None and type(flagged) is not bool]
    if wrong:
        raise ScoreError(f"an answer must be True, False or None: {sorted(wrong)}")
    cells = Counter((labels[pr] is Label.REGRESSION, flagged is True) for pr, flagged in answers)
    return Counts(cells[True, True], cells[False, True], cells[True, False], cells[False, False])


def wilson(hits: int, total: int) -> Optional[Tuple[float, float]]:
    """The 95% Wilson range of a share, or None if there is nothing to take a share of."""
    if not 0 <= hits <= total:
        raise ScoreError(f"{hits} of {total} is not a share")
    if total == 0:
        return None
    share, spread = hits / total, Z95 ** 2 / total
    middle = share + spread / 2
    half = Z95 * math.sqrt(share * (1 - share) / total + spread / (4 * total))
    return max(0.0, (middle - half) / (1 + spread)), min(1.0, (middle + half) / (1 + spread))


def score_runs(
    labels: Mapping[str, Label], runs: Mapping[int, Iterable[Tuple[str, Optional[bool]]]]
) -> Dict[str, Any]:
    """Score each run on its own, then give the lowest and highest of each value."""
    if not runs:
        raise ScoreError("there are no runs to score")
    scored = []
    for number in sorted(runs):
        answers = list(runs[number])
        counts = count(labels, answers)
        silent = Counter(labels[pr].value for pr, flagged in answers if flagged is None)
        scored.append({
            "run": number, **asdict(counts),
            "no_usable_answer": {label.value: silent[label.value] for label in Label},
            **{name: getattr(counts, name) for name in METRICS},
            "precision_95_range": wilson(counts.true_positives,
                                         counts.true_positives + counts.false_positives),
            "recall_95_range": wilson(counts.true_positives,
                                      counts.true_positives + counts.false_negatives),
        })
    spread = {}
    for name in METRICS:
        values = [run[name] for run in scored if run[name] is not None]
        spread[name] = {"lowest": min(values), "highest": max(values),
                        "undefined_runs": len(scored) - len(values)} if values else None
    return {"prs": len(labels), "regressions": sum(x is Label.REGRESSION for x in labels.values()),
            "runs": scored, "spread": spread}
