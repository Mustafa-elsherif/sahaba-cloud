"""Run the C simulator over a prepared trace."""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .trace import Trace


def binary() -> str:
    found = os.environ.get("SAHABA_SIM") or shutil.which("sahaba-sim")
    if not found:
        raise FileNotFoundError("sahaba-sim not found; build it with `make` or set SAHABA_SIM")
    return found


def write_bin(trace: Trace, path: Path) -> None:
    """The simulator's input: counts, offsets, minutes, invocations and memory, little-endian."""
    with path.open("wb") as f:
        np.asarray([len(trace), len(trace.minutes)], dtype="<i8").tofile(f)
        trace.offsets.astype("<i8").tofile(f)
        trace.minutes.astype("<i4").tofile(f)
        trace.counts.astype("<i4").tofile(f)
        trace.memory_mb.astype("<f8").tofile(f)


@dataclass
class Result:
    invocations: np.ndarray  # second week, per app
    inv_minutes: np.ndarray
    cold: np.ndarray
    waste: np.ndarray  # minutes loaded without an invocation
    choice: np.ndarray  # the candidate a tuned policy picked, -1 otherwise


def run(bin_path: Path, policy: list[str]) -> Result:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.csv"
        command = [binary(), str(bin_path), str(out), *policy]
        done = subprocess.run(command, capture_output=True, text=True)  # noqa: S603 - our own binary
        if done.returncode != 0:
            raise RuntimeError(done.stderr.strip() or f"sahaba-sim exited with {done.returncode}")
        with out.open() as f:
            rows = list(csv.DictReader(f))

    def col(k: str) -> np.ndarray:
        return np.asarray([int(r[k]) for r in rows], dtype=np.int64)

    return Result(
        col("invocations"), col("inv_minutes"), col("cold"), col("waste_minutes"), col("choice")
    )
