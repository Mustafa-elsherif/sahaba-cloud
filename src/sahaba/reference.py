"""A slow Python mirror of the simulator's policies, for testing the C code line by line."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

DAY = 1440
EVAL_FROM = 7 * DAY
END = 14 * DAY
BINS = 240


@dataclass
class Fixed:
    keep: int


@dataclass
class Hybrid:
    head: float = 5
    tail: float = 99
    cv: float = 2
    min_samples: int = 10
    fallback: int = BINS


@dataclass
class Hist:
    bins: list[int] = field(default_factory=lambda: [0] * (BINS + 1))
    n: int = 0
    oob: int = 0
    last_oob: list[int] = field(default_factory=list)
    cv: float = 0.0
    cv_n: int = 0

    def add(self, it: int) -> None:
        if it > BINS:
            self.oob += 1
            self.last_oob = ([*self.last_oob, it])[-4:]
        else:
            self.bins[it] += 1
        self.n += 1

    def rank(self, k: int) -> int:
        seen = 0
        for b in range(1, BINS + 1):
            seen += self.bins[b]
            if seen >= k:
                return b
        return BINS + 1

    def coefficient(self) -> float:
        counts = self.bins[1:]
        mean = sum(counts) / BINS
        if mean <= 0:
            return 0.0
        var = sum(c * c for c in counts) / BINS - mean * mean
        return math.sqrt(max(var, 0)) / mean


def window(p: Fixed | Hybrid, h: Hist, t: int) -> tuple[int, int]:
    if isinstance(p, Fixed):
        return t + 1, t + p.keep
    inb = h.n - h.oob
    if h.n >= p.min_samples and h.oob * 2 > h.n:
        mean = sum(h.last_oob) / len(h.last_oob)
        return t + math.floor(0.85 * mean), t + math.ceil(1.15 * mean)
    if h.n >= p.min_samples and (h.cv_n == 0 or h.n - h.cv_n >= max(h.cv_n // 8, 16)):
        h.cv, h.cv_n = h.coefficient(), h.n
    if h.n >= p.min_samples and inb > 0 and h.cv >= p.cv:
        head = h.rank(math.ceil(max(p.head / 100 * inb, 1)))
        tail = h.rank(math.ceil(p.tail / 100 * inb))
        return t + max(math.floor(head * 0.9), 1), t + math.ceil(tail * 1.1)
    return t + 1, t + p.fallback


def replay(p: Fixed | Hybrid, minutes, counts, lo=0, hi=END, score_from=EVAL_FROM) -> dict:
    s = {"invocations": 0, "inv_minutes": 0, "cold": 0, "waste": 0}
    h = Hist()
    start, stop, prev = -1, -2, -1

    def loaded_between(a: int, b: int) -> int:
        a, b = max(a, start, score_from), min(b, stop)
        return max(b - a + 1, 0)

    for t, c in zip(minutes, counts, strict=True):
        if t < lo:
            continue
        if t >= hi:
            break
        warm = start <= t <= stop
        if t >= score_from:
            s["invocations"] += c
            s["inv_minutes"] += 1
            s["cold"] += not warm
            if prev >= 0:
                s["waste"] += loaded_between(prev + 1, t - 1)
        if prev >= 0:
            h.add(t - prev)
        start, stop = window(p, h, t)
        prev = t
    if prev >= 0:
        s["waste"] += loaded_between(prev + 1, hi - 1)
    return s
