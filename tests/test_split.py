from __future__ import annotations

import random
import unittest
from typing import List, Sequence, Tuple

from bench.identity import IdentityError, RepositoryIdentity
from bench.regbench import BenchmarkPR, Label
from bench.split import (
    FINAL,
    SAMPLE_TARGET,
    SEED,
    TUNING,
    TUNING_TARGET,
    InfeasibleSplitError,
    LabelCounts,
    Repository,
    SplitError,
    build_split,
    draw_without_replacement,
    index_below,
    render_json,
    seeded_shuffle,
    select_tuning,
    split_to_json,
)
from tests.fixtures import CONTENT_MARKERS, SYNTHETIC_REPOSITORIES, identities_for, make_prs


def repository(name: str, regression: int, clean: int, github_id: int) -> Repository:
    return Repository(
        identity=RepositoryIdentity(github_id=github_id, full_name=name),
        prs=tuple(make_prs([(name, regression, clean)])),
    )


def order_of(spec: Sequence[Tuple[int, int]]) -> List[Repository]:
    return [repository(f"o/r{i}", r, c, i + 1) for i, (r, c) in enumerate(spec)]


class GeneratorTest(unittest.TestCase):
    def test_python_guarantees_this_random_sequence(self) -> None:
        # Python documents that random() repeats for a given seed across versions.
        rng = random.Random(42)
        self.assertEqual(
            [rng.random() for _ in range(4)],
            [0.6394267984578837, 0.025010755222666936, 0.27502931836911926, 0.22321073814882275],
        )

    def test_shuffle_matches_a_hand_computed_fisher_yates(self) -> None:
        # i=4: j=floor(.639*5)=3; i=3: j=floor(.025*4)=0; i=2: j=floor(.275*3)=0;
        # i=1: j=floor(.223*2)=0. [0,1,2,3,4] -> [0,1,2,4,3] -> [4,1,2,0,3] -> [2,1,4,0,3]
        # -> [1,2,4,0,3].
        self.assertEqual(seeded_shuffle([0, 1, 2, 3, 4], 42), [1, 2, 4, 0, 3])

    def test_shuffle_is_a_permutation_and_repeatable(self) -> None:
        items = list(range(62))
        first = seeded_shuffle(items, SEED)
        self.assertEqual(sorted(first), items)
        self.assertEqual(first, seeded_shuffle(items, SEED))
        self.assertNotEqual(first, seeded_shuffle(items, SEED + 1))
        self.assertEqual(items, list(range(62)))  # input untouched

    def test_index_below(self) -> None:
        rng = random.Random(0)
        self.assertTrue(all(0 <= index_below(rng, 3) < 3 for _ in range(1000)))
        with self.assertRaises(ValueError):
            index_below(rng, 0)

    def test_draw_without_replacement(self) -> None:
        drawn = draw_without_replacement(list("abcdefghij"), 4, random.Random(SEED))
        self.assertEqual(len(drawn), len(set(drawn)))
        self.assertEqual(drawn, draw_without_replacement(list("abcdefghij"), 4, random.Random(SEED)))
        self.assertEqual(draw_without_replacement(list("abc"), 0, random.Random(SEED)), [])
        for k in (-1, 4):
            with self.subTest(k=k), self.assertRaises(SplitError):
                draw_without_replacement(list("abc"), k, random.Random(SEED))


class SelectTuningTest(unittest.TestCase):
    def test_takes_earlier_repository_when_both_fit(self) -> None:
        self.assertEqual(select_tuning(order_of([(1, 0), (1, 0)]), LabelCounts(1, 0)), (True, False))

    def test_skips_a_repository_only_when_it_blocks_an_exact_split(self) -> None:
        # Taking (1,0) first leaves 1 regression, which (2,0) cannot supply exactly.
        self.assertEqual(select_tuning(order_of([(1, 0), (2, 0)]), LabelCounts(2, 0)), (False, True))

    def test_finds_an_exact_split_a_plain_greedy_pass_would_miss(self) -> None:
        # Greedy-in-order takes (1,1), then neither (2,0) nor (0,2) fits: stuck at (1,1).
        # The search skips (1,1) and takes (2,0) + (0,2) = (2,2).
        take = select_tuning(order_of([(1, 1), (2, 0), (0, 2)]), LabelCounts(2, 2))
        self.assertEqual(take, (False, True, True))

    def test_mixed_label_repositories_get_no_special_treatment(self) -> None:
        mixed_first = order_of([(1, 1), (1, 0), (0, 1)])
        mixed_last = order_of([(1, 0), (0, 1), (1, 1)])
        self.assertEqual(select_tuning(mixed_first, LabelCounts(1, 1)), (True, False, False))
        self.assertEqual(select_tuning(mixed_last, LabelCounts(1, 1)), (True, True, False))

    def test_proves_infeasibility_with_evidence(self) -> None:
        with self.assertRaises(InfeasibleSplitError) as caught:
            select_tuning(order_of([(2, 0), (2, 0), (0, 3)]), LabelCounts(1, 1))
        message = str(caught.exception)
        self.assertIn("no set of whole repositories gives exactly 1 regression and 1 clean", message)
        self.assertIn("Closest reachable tuning counts", message)

    def test_negative_target(self) -> None:
        with self.assertRaises(SplitError):
            select_tuning(order_of([(1, 0)]), LabelCounts(-1, 0))


class BuildSplitTest(unittest.TestCase):
    def setUp(self) -> None:
        self.prs = make_prs(SYNTHETIC_REPOSITORIES)
        self.identities = identities_for(name for name, _, _ in SYNTHETIC_REPOSITORIES)
        self.split = build_split(self.prs, self.identities)

    def test_fixture_has_enough_of_each_label(self) -> None:
        totals = LabelCounts.of(self.prs)
        self.assertGreaterEqual(totals.regression, 20)
        self.assertGreaterEqual(totals.clean, 20)

    def test_exact_counts(self) -> None:
        totals = LabelCounts.of(self.prs)
        self.assertEqual(LabelCounts.of(self.split.prs(TUNING)), TUNING_TARGET)
        self.assertEqual(LabelCounts.of(self.split.prs(FINAL)), totals.minus(TUNING_TARGET))
        self.assertEqual(LabelCounts.of(self.split.sample), SAMPLE_TARGET)

    def test_no_repository_on_both_sides(self) -> None:
        tuning = {r.identity.github_id for r in self.split.repositories(TUNING)}
        final = {r.identity.github_id for r in self.split.repositories(FINAL)}
        self.assertFalse(tuning & final)
        self.assertEqual(len(tuning | final), len(SYNTHETIC_REPOSITORIES))

    def test_every_pr_exactly_once_and_sample_from_tuning(self) -> None:
        placed = [pr.url for pr in self.split.prs(TUNING) + self.split.prs(FINAL)]
        self.assertEqual(sorted(placed), sorted(pr.url for pr in self.prs))
        self.assertEqual(len(placed), len(set(placed)))
        sample = [pr.url for pr in self.split.sample]
        self.assertEqual(len(sample), len(set(sample)))
        self.assertTrue(set(sample) <= {pr.url for pr in self.split.prs(TUNING)})

    def test_sample_records_draw_order_regression_first(self) -> None:
        labels = [pr.label for pr in self.split.sample]
        self.assertEqual(labels, [Label.REGRESSION] * 10 + [Label.CLEAN] * 10)
        document = split_to_json(self.split)
        self.assertEqual([item["draw_order"] for item in document["sample"]], list(range(1, 21)))

    def test_reproducible_regardless_of_input_order(self) -> None:
        reference = render_json(split_to_json(self.split))
        shuffled = list(self.prs)
        random.Random(7).shuffle(shuffled)
        reordered_identities = dict(reversed(list(self.identities.items())))
        again = build_split(shuffled, reordered_identities)
        self.assertEqual(render_json(split_to_json(again)), reference)

    def test_seed_changes_the_split(self) -> None:
        other = build_split(self.prs, self.identities, seed=SEED + 1)
        self.assertNotEqual(
            [r.identity for r in other.seeded_order], [r.identity for r in self.split.seeded_order]
        )

    def test_split_file_holds_only_links_labels_and_split(self) -> None:
        document = split_to_json(self.split)
        self.assertEqual(
            set(document),
            {"format", "purpose", "source", "procedure", "input_sha256", "counts",
             "repositories", "prs", "sample"},
        )
        self.assertEqual(
            {key for pr in document["prs"] for key in pr},
            {"url", "repository", "number", "label", "split"},
        )
        self.assertEqual(
            {key for pr in document["sample"] for key in pr},
            {"draw_order", "url", "repository", "number", "label"},
        )

    def test_renamed_repository_urls_group_together(self) -> None:
        prs = make_prs([("old/proj", 1, 0)]) + [
            BenchmarkPR("https://github.com/new/proj/pull/2", "new", "proj", 2, Label.CLEAN)
        ]
        same = RepositoryIdentity(github_id=7, full_name="new/proj")
        split = build_split(
            prs, {"old/proj": same, "new/proj": same},
            tuning_target=LabelCounts(1, 1), sample_target=LabelCounts(1, 1),
        )
        self.assertEqual(len(split.seeded_order), 1)
        self.assertEqual(len(split.seeded_order[0].prs), 2)

    def test_same_pr_under_old_and_new_names_is_a_duplicate(self) -> None:
        prs = make_prs([("old/proj", 1, 0)]) + [
            BenchmarkPR("https://github.com/new/proj/pull/1", "new", "proj", 1, Label.REGRESSION)
        ]
        same = RepositoryIdentity(github_id=7, full_name="new/proj")
        with self.assertRaisesRegex(SplitError, "more than once"):
            build_split(prs, {"old/proj": same, "new/proj": same},
                        tuning_target=LabelCounts(1, 0), sample_target=LabelCounts(0, 0))

    def test_missing_identity(self) -> None:
        identities = dict(self.identities)
        identities.pop(next(iter(identities)))
        with self.assertRaisesRegex(IdentityError, "no canonical identity"):
            build_split(self.prs, identities)

    def test_infeasible_inputs_give_a_clear_error(self) -> None:
        prs = make_prs([("a/one", 15, 0), ("a/two", 15, 0), ("a/three", 0, 25)])
        identities = identities_for(["a/one", "a/two", "a/three"])
        with self.assertRaisesRegex(InfeasibleSplitError, "no set of whole repositories"):
            build_split(prs, identities)
        with self.assertRaisesRegex(InfeasibleSplitError, "the input has only 15 and 0"):
            build_split(make_prs([("a/one", 15, 0)]), identities_for(["a/one"]))
        with self.assertRaisesRegex(SplitError, "no PRs to split"):
            build_split([], {})
        with self.assertRaisesRegex(SplitError, "larger than tuning"):
            build_split(self.prs, self.identities, sample_target=LabelCounts(21, 10))


class ReviewerLeakTest(unittest.TestCase):
    def test_content_markers_never_reach_the_split_file(self) -> None:
        # Records carry title, description, diff and comments; only links and labels may pass.
        prs = make_prs(SYNTHETIC_REPOSITORIES)
        text = render_json(split_to_json(build_split(prs, identities_for(
            name for name, _, _ in SYNTHETIC_REPOSITORIES))))
        for marker in CONTENT_MARKERS:
            self.assertNotIn(marker, text)


if __name__ == "__main__":
    unittest.main()
