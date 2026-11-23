import math

import numpy as np

from forest_flight.stats import bootstrap_mean_interval, paired_counts, spearman, wilson_interval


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
