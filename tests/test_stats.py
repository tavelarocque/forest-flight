import math

import numpy as np

from forest_flight.stats import (auc, bootstrap_mean_interval, mean_rank, paired_counts, permutation_pvalue,
                                 pick_best, pick_staged, place, spearman, stop_early, wilson_interval)


def test_wilson_interval_matches_known_values():
    lo, hi = wilson_interval(194, 200)  # 97%
    assert math.isclose(lo, 0.9361, abs_tol=2e-3) and math.isclose(hi, 0.9862, abs_tol=2e-3)
    lo, hi = wilson_interval(200, 200)
    assert hi == 1.0 and 0.97 < lo < 0.99  # never claims certainty from a perfect score


def test_spearman_orders_and_handles_ties():
    assert math.isclose(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
    assert math.isclose(spearman([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)
    assert math.isnan(spearman([1, 1, 1, 1], [1, 2, 3, 4]))
    assert 0.0 < spearman([1, 2, 2, 4], [1, 3, 2, 4]) < 1.0


def test_bootstrap_interval_brackets_the_mean_and_is_repeatable():
    values = [0.76, 0.53, 0.81, 0.60, 0.70]
    lo, hi = bootstrap_mean_interval(values)
    assert lo < np.mean(values) < hi
    assert (lo, hi) == bootstrap_mean_interval(values)


def test_paired_counts():
    a = [True, True, False, False, True]
    b = [True, False, True, False, True]
    assert paired_counts(a, b) == (2, 1, 1, 1)


def test_auc_is_one_when_separated_half_when_uninformative():
    assert auc([0.1, 0.2, 0.8, 0.9], [False, False, True, True]) == 1.0
    assert auc([0.9, 0.8, 0.2, 0.1], [False, False, True, True]) == 0.0
    assert auc([0.5, 0.5, 0.5, 0.5], [False, True, False, True]) == 0.5
    assert math.isnan(auc([0.1, 0.2], [False, False]))  # nothing to separate


def test_pick_best_breaks_ties_by_the_second_score_then_by_position():
    assert pick_best([90, 95, 80]) == 1
    assert pick_best([95, 95, 80], tiebreak=[97, 99, 100]) == 1
    assert pick_best([95, 95, 95], tiebreak=[99, 99, 98]) == 0
    assert pick_best([95, 95]) == 0


def test_place_counts_only_strictly_better_values():
    scores = [88, 70, 88, 36]
    assert place(scores, 0) == 1 and place(scores, 2) == 1  # tied for first
    assert place(scores, 1) == 3 and place(scores, 3) == 4


def test_permutation_pvalue_is_small_for_matching_orders_and_large_for_none():
    x = list(range(10))
    assert permutation_pvalue(x, x, trials=2000) < 0.01
    assert permutation_pvalue(x, [3, 9, 0, 6, 2, 8, 5, 1, 7, 4], trials=2000) > 0.2
    assert permutation_pvalue(x, x, trials=500) == permutation_pvalue(x, x, trials=500)  # repeatable


def test_mean_rank_puts_every_condition_on_the_same_scale():
    # One condition swings wildly and one barely moves. Averaging raw scores would follow
    # the wild one. Averaging ranks gives each an equal say.
    wild, calm = [0, 100, 0, 100], [99.0, 97.0, 99.5, 98.0]
    assert set(np.argsort(np.mean([wild, calm], axis=0))[-2:]) == {1, 3}  # raw averages just follow the wild one
    combined = mean_rank([wild, calm])
    assert np.allclose(combined, [(1.5 + 3) / 2, (3.5 + 1) / 2, (1.5 + 4) / 2, (3.5 + 2) / 2])
    assert np.allclose(mean_rank([[5, 5, 5]]), [2, 2, 2])  # all tied


def test_pick_staged_checks_first_and_optimises_second():
    primary = [99, 80, 85, 85, 70]
    left, right = [0, 100, 96, 92, 100], [100, 90, 100, 90, 20]
    # item 0 has the best primary score and fails a check, so it cannot be kept
    assert pick_staged(primary, [left, right], bar=90) == 2
    assert pick_staged(primary, [left, right], bar=90, tiebreak=[0, 1, 2, 3, 4]) == 3  # 85 against 85, later wins
    assert pick_staged(primary, [right], bar=90) == 0  # with only the check it passes, item 0 is back
    # nothing passes: the least bad on its worst check is kept, whatever its primary score
    assert pick_staged([99, 10, 50], [[0, 60, 40], [100, 70, 100]], bar=90) == 1
    assert pick_staged([10, 99], [[60, 60], [70, 80]], bar=90) == 1  # equal worst check, primary decides
    assert pick_staged(primary, [left, right], bar=0) == pick_best(primary)  # a check that always passes changes nothing
    # the other fallback: when nothing passes, ignore the checks and keep the best primary score
    assert pick_staged([99, 10, 50], [[0, 60, 40], [100, 70, 100]], bar=90, fallback="primary") == 0
    assert pick_staged(primary, [left, right], bar=90, fallback="primary") == 2  # something passes, so no fallback


def test_stop_early_waits_for_patience_readiness_and_the_earliest_point():
    choices = [0, 1, 1, 1, 4, 4, 4, 4]
    ready = [True] * 8
    assert stop_early(choices, ready, patience=2) == 4  # item 1 survived items 2 and 3
    assert stop_early(choices, ready, patience=2, earliest=6) == 7  # item 4 took over, then survived two more
    assert stop_early(choices, ready, patience=5) == 8  # never satisfied, runs to the end
    assert stop_early(choices, [False] * 4 + [True] * 4, patience=2) == 7  # not allowed to stop on an unready choice
    assert stop_early([0, 0, 0], [False] * 3, patience=1) == 3
