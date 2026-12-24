"""sahaba fetch | prepare | run | compare

    sahaba fetch                     # Azure Functions 2019, checked against its pinned digest
    sahaba prepare                   # sum functions into apps: data/apps.npz and data/apps.bin
    sahaba run hybrid 5 99 2 10      # score one policy over the second week
    sahaba compare                   # fixed 10, fixed 60, hybrid and tuned side by side

Policies: `fixed K` keeps an app loaded K minutes after each call; `hybrid HEAD TAIL CV MIN [FALLBACK]`
learns each app's idle times (Shahrad et al., ATC 2020); `tuned LAMBDA` picks, per app, the
candidate that did best over the first week, trading cold starts against LAMBDA times memory.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import metrics
from .sim import run, write_bin
from .trace import Trace, fetch, prepare

COMPARE = {"fixed 10": ["fixed", "10"], "fixed 60": ["fixed", "60"],
           "hybrid 5/99": ["hybrid", "5", "99", "2", "10"], "tuned 1": ["tuned", "1"]}  # fmt: skip


def check_policy(args: list[str]) -> list[str]:
    shapes = {"fixed": (1,), "hybrid": (4, 5), "tuned": (1,)}
    if not args or args[0] not in shapes or len(args) - 1 not in shapes[args[0]]:
        raise ValueError(
            "policy is `fixed K`, `hybrid HEAD TAIL CV MIN [FALLBACK]` or `tuned LAMBDA`"
        )
    for a in args[1:]:
        float(a)  # raises ValueError on anything else
    return args


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sahaba", description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=Path("data"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download and check the trace")
    sub.add_parser("prepare", help="sum functions into apps")
    r = sub.add_parser("run", help="score one policy")
    r.add_argument("policy", nargs="+")
    r.add_argument("--json", action="store_true")
    sub.add_parser("compare", help="score four policies")
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch":
            print(fetch(args.data))
            return 0
        if args.command == "prepare":
            trace = prepare(args.data / "csv")
            trace.save(args.data / "apps.npz")
            write_bin(trace, args.data / "apps.bin")
            print(f"{len(trace)} apps, {len(trace.minutes)} invocation minutes")
            return 0
        npz, bin_path = args.data / "apps.npz", args.data / "apps.bin"
        if not npz.exists():
            raise FileNotFoundError(f"no {npz}; run `sahaba fetch` and `sahaba prepare`")
        trace = Trace.load(npz)
        if not bin_path.exists():
            write_bin(trace, bin_path)
        base = metrics.summary(run(bin_path, COMPARE["fixed 10"]), trace.memory_mb)[
            "wasted_gb_minutes"
        ]
        policies = (
            {" ".join(args.policy): check_policy(args.policy)} if args.command == "run" else COMPARE
        )
        rows = {
            n: metrics.summary(run(bin_path, p), trace.memory_mb, base) for n, p in policies.items()
        }
        if getattr(args, "json", False):
            print(json.dumps(rows, indent=1))
            return 0
        print(f"{'policy':<16}{'p50':>7}{'p75':>7}{'p90':>7}{'always cold':>13}{'memory':>8}")
        for n, s in rows.items():
            print(
                f"{n:<16}{s['cold_p50']:>6.1f}%{s['cold_p75']:>6.1f}%{s['cold_p90']:>6.1f}%{s['always_cold']:>12.1f}%{s['memory']:>7.2f}x"
            )
        print("Cold-start share per app over the second week; memory wasted relative to fixed 10.")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"sahaba: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
