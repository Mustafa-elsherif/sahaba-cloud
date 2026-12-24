"""The C simulator and the Python mirror must agree on every app, for every policy."""

import numpy as np
import pytest

from sahaba import reference as ref
from sahaba.sim import run, write_bin
from sahaba.trace import Trace


def synthetic(seed: int, n: int = 60) -> Trace:
    rng = np.random.default_rng(seed)
    offsets, minutes, counts = [0], [], []
    for i in range(n):
        kind = i % 4
        if kind == 0:  # a timer: every 30 or 60 minutes with jitter
            period = int(rng.choice([30, 60]))
            m = np.arange(int(rng.integers(0, period)), ref.END, period)
            m = np.unique(np.clip(m + rng.integers(-1, 2, len(m)), 0, ref.END - 1))
        elif kind == 1:  # bursty
            m = np.unique(rng.integers(0, ref.END, int(rng.integers(1, 3000))))
        elif kind == 2:  # rare, with gaps longer than the histogram
            m = np.unique(rng.integers(0, ref.END, int(rng.integers(1, 30))))
        else:  # busy
            m = np.unique(rng.integers(0, ref.END, 12000))
        minutes.append(m.astype(np.int32))
        counts.append(rng.integers(1, 50, len(m)).astype(np.int32))
        offsets.append(offsets[-1] + len(m))
    return Trace(
        apps=np.asarray([f"a{i}" for i in range(n)]),
        memory_mb=np.where(np.arange(n) % 7 == 0, np.nan, rng.uniform(50, 800, n)),
        trigger=np.zeros(n, dtype=np.int8),
        offsets=np.asarray(offsets, dtype=np.int64),
        minutes=np.concatenate(minutes),
        counts=np.concatenate(counts),
    )


POLICIES = [
    (["fixed", "10"], ref.Fixed(10)),
    (["fixed", "0"], ref.Fixed(0)),
    (["fixed", "240"], ref.Fixed(240)),
    (["hybrid", "5", "99", "2", "10"], ref.Hybrid(5, 99, 2, 10)),
    (["hybrid", "0", "99", "0", "10"], ref.Hybrid(0, 99, 0, 10)),
    (["hybrid", "25", "75", "1", "3"], ref.Hybrid(25, 75, 1, 3)),
    (["hybrid", "5", "99", "2", "10", "10"], ref.Hybrid(5, 99, 2, 10, 10)),
]


@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize(
    ("args", "policy"), POLICIES, ids=lambda x: " ".join(x) if isinstance(x, list) else ""
)
def test_c_matches_python(sim, tmp_path, seed, args, policy):
    t = synthetic(seed)
    write_bin(t, tmp_path / "apps.bin")
    got = run(tmp_path / "apps.bin", args)
    for i in range(len(t)):
        m, c = t.of(i)
        want = ref.replay(policy, m.tolist(), c.tolist())
        assert (got.invocations[i], got.inv_minutes[i], got.cold[i], got.waste[i]) == (
            want["invocations"],
            want["inv_minutes"],
            want["cold"],
            want["waste"],
        ), (i, args)
