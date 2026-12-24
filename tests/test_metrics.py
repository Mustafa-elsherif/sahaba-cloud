import numpy as np

from sahaba import metrics
from sahaba.sim import Result


def result(inv, cold, waste):
    n = len(inv)
    return Result(
        np.asarray(inv), np.asarray(inv), np.asarray(cold), np.asarray(waste), np.full(n, -1)
    )


def test_summary_skips_apps_not_called_in_the_second_week():
    r = result([10, 0, 4, 2], [5, 0, 4, 0], [100, 999, 0, 10])
    s = metrics.summary(r, np.asarray([1024.0, 1024.0, np.nan, 512.0]))
    assert s["apps"] == 3
    assert s["always_cold"] == round(100 / 3, 2)
    assert s["cold_p50"] == 50.0
    assert s["wasted_gb_minutes"] == 100 + 5  # the uncalled app's waste is not counted
    assert s["cold_all"] == round(100 * 9 / 16, 4)


def test_memory_relative_to_a_baseline_and_default_memory():
    r = result([1], [0], [1024])
    s = metrics.summary(r, np.asarray([np.nan]), baseline_gb_minutes=75)
    assert s["wasted_gb_minutes"] == 150 and s["memory"] == 2.0


def test_cdf_runs_from_best_to_worst():
    r = result([10, 10, 10, 10], [0, 1, 5, 10], [0, 0, 0, 0])
    c = metrics.cdf(r, points=5)
    assert c[0] == 0 and c[-1] == 100 and c == sorted(c)
