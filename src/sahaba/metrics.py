"""Score a policy the way the study does: per-app cold-start share and memory wasted."""

from __future__ import annotations

import numpy as np

from .sim import Result

DEFAULT_MB = 150.0  # memory for the 3% of apps the trace gives none, near the trace's median


def memory(mb: np.ndarray) -> np.ndarray:
    return np.where(np.isnan(mb), DEFAULT_MB, mb)


def summary(r: Result, mb: np.ndarray, baseline_gb_minutes: float | None = None) -> dict:
    """Over apps invoked in the second week: the cold share per app, and memory wasted."""
    live = r.invocations > 0
    share = 100 * r.cold[live] / r.invocations[live]
    gb_minutes = float((r.waste * memory(mb) / 1024)[live].sum())
    out = {
        "apps": int(live.sum()),
        "cold_p50": round(float(np.percentile(share, 50)), 2),
        "cold_p75": round(float(np.percentile(share, 75)), 2),
        "cold_p90": round(float(np.percentile(share, 90)), 2),
        "always_cold": round(float(np.mean(share >= 99.999) * 100), 2),
        "cold_all": round(float(100 * r.cold[live].sum() / r.invocations[live].sum()), 4),
        "wasted_gb_minutes": round(gb_minutes),
    }
    if baseline_gb_minutes:
        out["memory"] = round(gb_minutes / baseline_gb_minutes, 3)
    return out


def cdf(r: Result, points: int = 101) -> list[float]:
    """The per-app cold share at each percentile 0..100, for the page's curves."""
    live = r.invocations > 0
    share = 100 * r.cold[live] / r.invocations[live]
    return [round(float(v), 2) for v in np.percentile(share, np.linspace(0, 100, points))]
