"""Hand-worked cases: what counts as a cold start and as wasted memory."""

from sahaba import reference as ref

W = ref.EVAL_FROM  # the first scored minute


def score(policy, minutes):
    return ref.replay(policy, minutes, [1] * len(minutes))


def test_fixed_keep_alive_warm_inside_the_window_cold_after():
    s = score(ref.Fixed(10), [W, W + 10, W + 21])
    assert s["cold"] == 2  # the first, and the one 11 minutes after the second
    # 9 idle minutes loaded between the first two, 10 after the second, 10 at the end
    assert s["waste"] == 9 + 10 + 10


def test_the_first_week_warms_the_app_but_is_not_scored():
    s = score(ref.Fixed(10), [W - 5, W + 2])
    assert s["inv_minutes"] == 1 and s["cold"] == 0
    assert s["waste"] == 2 + 10  # minutes W and W+1 before the invocation, then the tail


def test_zero_keep_alive_is_always_cold_and_wastes_nothing():
    s = score(ref.Fixed(0), [W, W + 1, W + 2])
    assert s["cold"] == 3 and s["waste"] == 0


def test_hybrid_unloads_a_timer_and_loads_it_back_in_time():
    # A timer every 30 minutes all fortnight: the histogram learns the gap.
    minutes = list(range(0, ref.END, 30))
    hybrid, fixed = score(ref.Hybrid(), minutes), score(ref.Fixed(10), minutes)
    assert hybrid["cold"] == 0 and fixed["cold"] == hybrid["inv_minutes"]
    # It is loaded only from 27 to 33 minutes after each call, not for 30 minutes.
    assert hybrid["waste"] < hybrid["inv_minutes"] * 4


def test_hybrid_forecasts_gaps_longer_than_the_histogram():
    minutes = list(range(0, ref.END, 600))  # every ten hours
    s = score(ref.Hybrid(), minutes)
    assert s["cold"] == 0
    assert s["waste"] <= s["inv_minutes"] * (690 - 510 + 1)


def test_rank_and_coefficient():
    h = ref.Hist()
    for it in [1] * 9 + [50]:
        h.add(it)
    assert h.rank(1) == 1 and h.rank(9) == 1 and h.rank(10) == 50
    assert h.coefficient() > 2
