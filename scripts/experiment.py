"""Replay every policy over the second week of Azure's trace and write docs/results.json.

python scripts/experiment.py            # needs data/apps.npz from `sahaba prepare`
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sahaba import metrics
from sahaba.sim import run, write_bin
from sahaba.trace import TRIGGERS, Trace

ROOT = Path(__file__).resolve().parents[1]
FIXED = [1, 2, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240]
HYBRID = {"5/99 (the paper's)": ["5", "99", "2", "10"], "1/99": ["1", "99", "2", "10"],
          "5/99.9": ["5", "99.9", "2", "10"], "10/90": ["10", "90", "2", "10"],
          "no pre-warming": ["0", "99", "2", "10"],
          "5/99, 10-minute fallback": ["5", "99", "2", "10", "10"],
          "5/99, 60-minute fallback": ["5", "99", "2", "10", "60"]}  # fmt: skip
LAMBDAS = [0.01, 0.03, 0.1, 0.3, 1, 3, 10]
CANDIDATES = ["fixed 1", "fixed 5", "fixed 10", "fixed 20", "fixed 60", "fixed 120", "fixed 240",
              "hybrid 5/99", "hybrid 1/99", "hybrid 5/95", "hybrid 10/90", "hybrid 25/75",
              "hybrid 5/99.9", "hybrid 0/99, any CV"]  # fmt: skip


def main() -> None:
    t0 = time.time()
    trace = Trace.load(ROOT / "data/apps.npz")
    bin_path = ROOT / "data/apps.bin"
    if not bin_path.exists():
        write_bin(trace, bin_path)
    mb = trace.memory_mb
    base_r = run(bin_path, ["fixed", "10"])
    base = metrics.summary(base_r, mb)["wasted_gb_minutes"]
    out: dict = {"apps": len(trace), "invocations": int(trace.counts.sum()),
                 "invocation_minutes": len(trace.minutes), "baseline": "fixed 10"}  # fmt: skip
    results = {}
    for k in FIXED:
        results[f"fixed {k}"] = run(bin_path, ["fixed", str(k)])
    for name, args in HYBRID.items():
        results[f"hybrid {name}"] = run(bin_path, ["hybrid", *args])
    for lam in LAMBDAS:
        results[f"tuned {lam:g}"] = run(bin_path, ["tuned", str(lam)])
    out["policies"] = {name: metrics.summary(r, mb, base) for name, r in results.items()}
    out["cdf"] = {
        n: metrics.cdf(results[n])
        for n in ["fixed 10", "fixed 60", "hybrid 5/99 (the paper's)", "tuned 1"]
    }

    # By trigger and by how often the app is called, for three policies.
    live = base_r.invocations > 0
    per_day = base_r.inv_minutes / 7
    bands = {"under once an hour": per_day < 24, "hourly to every few minutes": (per_day >= 24) & (per_day < 288),
             "more often": per_day >= 288}  # fmt: skip
    groups = {f"trigger {t}": trace.trigger == i for i, t in enumerate(TRIGGERS)} | bands
    out["groups"] = {}
    for g, mask in groups.items():
        m = mask & live
        if m.sum() < 50:
            continue
        row = {"apps": int(m.sum())}
        for name in ["fixed 10", "hybrid 5/99 (the paper's)", "tuned 1"]:
            r = results[name]
            share = 100 * r.cold[m] / r.invocations[m]
            row[name] = {"cold_p75": round(float(np.percentile(share, 75)), 2),
                         "memory": round(float((r.waste * metrics.memory(mb))[m].sum() / (base_r.waste * metrics.memory(mb))[m].sum()), 3)}  # fmt: skip
        out["groups"][g] = row
    chosen = results["tuned 1"].choice
    out["tuned_choices"] = {
        CANDIDATES[k]: int((chosen == k).sum())
        for k in range(len(CANDIDATES))
        if (chosen == k).any()
    }
    out["seconds"] = round(time.time() - t0)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs/results.json").write_text(json.dumps(out, indent=1) + "\n")
    for name in ["fixed 10", "fixed 60", "hybrid 5/99 (the paper's)", "tuned 0.3", "tuned 1"]:
        print(f"{name:28s}", out["policies"][name])


if __name__ == "__main__":
    main()
