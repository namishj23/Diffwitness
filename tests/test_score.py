"""The scoring rules of DECISIONS.md D37, with every expected value worked out by hand."""

from __future__ import annotations

import unittest
from typing import List, Optional, Tuple

from bench.regbench import Label
from bench.score import Counts, ScoreError, count, score_runs, wilson

R, C = Label.REGRESSION, Label.CLEAN


def case(text: str) -> Tuple[dict, List[Tuple[str, Optional[bool]]]]:
    """Each word is one PR: its label (R or C), then + flagged, - not flagged, ? no answer."""
    labels, answers = {}, []
    for number, word in enumerate(text.split()):
        labels[f"pr{number}"] = {"R": R, "C": C}[word[0]]
        answers.append((f"pr{number}", {"+": True, "-": False, "?": None}[word[1]]))
    return labels, answers


class CountTest(unittest.TestCase):
    def test_values_worked_out_by_hand(self) -> None:
        cases = {  # text: counts (TP, FP, FN, TN), precision, recall, F1
            "R+ R+ R- R- C+ C- C- C-": ((2, 1, 2, 3), 2 / 3, 1 / 2, 4 / 7),
            "R+ C-": ((1, 0, 0, 1), 1.0, 1.0, 1.0),
            "R- C+": ((0, 1, 1, 0), 0.0, 0.0, 0.0),
            "R- C-": ((0, 0, 1, 1), None, 0.0, 0.0),  # nothing flagged: precision is undefined
            "C- C-": ((0, 0, 0, 2), None, None, None),
            "C+ C-": ((0, 1, 0, 1), 0.0, None, 0.0),
            "R? C?": ((0, 0, 1, 1), None, 0.0, 0.0),  # no answer counts as not flagged
            "R+ R? C+ C?": ((1, 1, 1, 1), 1 / 2, 1 / 2, 1 / 2),
        }
        for text, (counts, precision, recall, f1) in cases.items():
            with self.subTest(text):
                result = count(*case(text))
                self.assertEqual(result, Counts(*counts))
                self.assertEqual((result.precision, result.recall), (precision, recall))
                if f1 is None:
                    self.assertIsNone(result.f1)
                else:
                    self.assertAlmostEqual(result.f1, f1)

    def test_incomplete_or_unclear_runs_are_refused(self) -> None:
        labels, answers = case("R+ C-")
        broken = {
            "missing": answers[:1], "nothing": [], "unknown": [*answers, ("pr9", True)],
            "repeated": [*answers, answers[0]], "text": [answers[0], ("pr1", "false")],
            "number": [answers[0], ("pr1", 0)],
        }
        for name, bad in broken.items():
            with self.subTest(name), self.assertRaises(ScoreError):
                count(labels, bad)
        with self.subTest("no labels"), self.assertRaises(ScoreError):
            count({}, [])
        with self.subTest("a label as text"), self.assertRaises(ScoreError):
            count({"pr0": "regression", "pr1": C}, answers)


class WilsonTest(unittest.TestCase):
    def test_the_ranges_printed_in_roadmap_v2(self) -> None:
        printed = {(28.5, 57): (37, 63), (20, 40): (35, 65), (15, 30): (33, 67), (12, 100): (7, 20)}
        for (hits, total), (low, high) in printed.items():
            with self.subTest(total=total):
                found = wilson(hits, total)
                self.assertEqual((round(100 * found[0]), round(100 * found[1])), (low, high))

    def test_edges(self) -> None:
        self.assertIsNone(wilson(0, 0))
        self.assertEqual(wilson(0, 10)[0], 0.0)
        self.assertAlmostEqual(wilson(10, 10)[1], 1.0)
        for hits, total in ((-1, 5), (6, 5)):
            with self.subTest(hits=hits), self.assertRaises(ScoreError):
                wilson(hits, total)


class ScoreRunsTest(unittest.TestCase):
    def test_runs_are_scored_apart_and_never_merged(self) -> None:
        labels, first = case("R+ R+ C+ C-")
        _, second = case("R- R? C- C-")
        result = score_runs(labels, {2: second, 1: first})
        self.assertEqual([run["run"] for run in result["runs"]], [1, 2])
        self.assertEqual((result["prs"], result["regressions"]), (4, 2))
        self.assertEqual(result["runs"][1]["no_usable_answer"], {"regression": 1, "clean": 0})
        self.assertEqual(result["spread"]["recall"],
                         {"lowest": 0.0, "highest": 1.0, "undefined_runs": 0})
        self.assertEqual(result["spread"]["precision"],  # undefined in the second run
                         {"lowest": 2 / 3, "highest": 2 / 3, "undefined_runs": 1})

    def test_ranges_and_totals_use_the_right_counts(self) -> None:
        labels, answers = case("R+ R+ R- R- R- C+ C- C-")  # precision 2 of 3, recall 2 of 5
        result = score_runs(labels, {1: answers})
        run = result["runs"][0]
        self.assertEqual((run["precision_95_range"], run["recall_95_range"]),
                         (wilson(2, 3), wilson(2, 5)))
        self.assertEqual((result["prs"], result["regressions"]), (8, 5))
        self.assertEqual(set(result["spread"]), {"precision", "recall", "f1"})
        self.assertEqual(result["spread"]["f1"]["lowest"], run["f1"])
        self.assertAlmostEqual(run["f1"], 1 / 2)

    def test_one_incomplete_run_stops_the_whole_score(self) -> None:
        labels, answers = case("R+ C-")
        with self.assertRaises(ScoreError):
            score_runs(labels, {1: answers, 2: answers[:1]})
        with self.assertRaises(ScoreError):
            score_runs(labels, {})


if __name__ == "__main__":
    unittest.main()
