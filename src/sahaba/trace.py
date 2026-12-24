"""Fetch Azure Functions' 2019 trace at a pinned digest and turn it into per-app invocation minutes.

The trace (Shahrad et al., "Serverless in the Wild", USENIX ATC 2020) counts, for every function,
its invocations in each minute of 14 days in July 2019. A keep-alive policy acts on an application,
which is loaded and unloaded as a whole, so functions are summed into their application.
"""

from __future__ import annotations

import hashlib
import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

URL = (
    "https://github.com/Azure/AzurePublicDataset/releases/download/dataset-functions-2019/"
    "azurefunctions_dataset2019_azurefunctions-dataset2019.tar.xz"
)
SHA256 = "aff8b3ca7240a41a109e4ee598e0a96e45fcb92e7b8395ac19cb3748cd260d89"
DAYS = 14
MINUTES = 1440
MEMORY_DAYS = 12  # the memory files cover the first 12 days
TRIGGERS = ("http", "timer", "event", "queue", "storage", "orchestration", "others")


@dataclass
class Trace:
    apps: np.ndarray  # hashed app ids
    memory_mb: np.ndarray  # median of the daily average allocated memory, NaN when unknown
    trigger: np.ndarray  # index into TRIGGERS of the trigger with the most invocations
    offsets: np.ndarray  # app i's minutes are minutes[offsets[i]:offsets[i+1]]
    minutes: np.ndarray  # minutes of the 14 days with at least one invocation, sorted per app
    counts: np.ndarray  # invocations in that minute

    def save(self, path: Path) -> None:
        np.savez_compressed(path, **self.__dict__)

    @classmethod
    def load(cls, path: Path) -> Trace:
        with np.load(path, allow_pickle=False) as z:
            return cls(**{k: z[k] for k in cls.__dataclass_fields__})

    def __len__(self) -> int:
        return len(self.apps)

    def of(self, i: int) -> tuple[np.ndarray, np.ndarray]:
        a, b = self.offsets[i], self.offsets[i + 1]
        return self.minutes[a:b], self.counts[a:b]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(folder: Path) -> Path:
    """Download the archive once, check its digest, and unpack its CSV files."""
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / "azurefunctions-dataset2019.tar.xz"
    if not archive.exists() or sha256(archive) != SHA256:
        part = archive.with_suffix(".part")
        with urllib.request.urlopen(URL, timeout=120) as r, part.open("wb") as f:
            while block := r.read(1 << 20):
                f.write(block)
        if (got := sha256(part)) != SHA256:
            part.unlink()
            raise RuntimeError(f"the trace's digest is {got}, expected {SHA256}")
        part.replace(archive)
    out = folder / "csv"
    out.mkdir(exist_ok=True)
    with tarfile.open(archive, "r:xz") as tar:
        for member in tar.getmembers():
            name = member.name.removeprefix("./")
            # Only plain files at the top of the archive: no folders, no parent paths, no links.
            if (
                not member.isfile()
                or "/" in name
                or "\\" in name
                or name.startswith("..")
                or not name.endswith(".csv")
            ):
                continue
            if not (out / name).exists():
                src = tar.extractfile(member)
                assert src is not None
                (out / name).write_bytes(src.read())
    return out


def prepare(csv: Path) -> Trace:
    """Sum each app's functions per minute over the 14 days, with its memory and main trigger."""
    import duckdb

    con = duckdb.connect()
    con.execute("SET enable_progress_bar = false")
    cols = ", ".join(f'sum("{m}")::BIGINT' for m in range(1, MINUTES + 1))
    rows: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {}
    votes: dict[str, dict[str, int]] = {}
    for day in range(DAYS):
        f = csv / f"invocations_per_function_md.anon.d{day + 1:02d}.csv"
        q = f"SELECT HashApp, Trigger, {cols} FROM read_csv('{f}', header=true) GROUP BY HashApp, Trigger"  # noqa: S608 - our own file names
        by_app: dict[str, np.ndarray] = {}
        for app, trig, *counts in con.execute(q).fetchall():
            c = np.asarray(counts, dtype=np.int64)
            v = votes.setdefault(app, {})
            v[trig] = v.get(trig, 0) + int(c.sum())
            by_app[app] = by_app[app] + c if app in by_app else c
        for app, c in by_app.items():
            nz = np.flatnonzero(c)
            if len(nz):
                rows.setdefault(app, []).append((nz + day * MINUTES, c[nz]))
    mem: dict[str, list[float]] = {}
    for day in range(MEMORY_DAYS):
        f = csv / f"app_memory_percentiles.anon.d{day + 1:02d}.csv"
        q = f"SELECT HashApp, AverageAllocatedMb FROM read_csv('{f}', header=true)"  # noqa: S608
        for app, mb in con.execute(q).fetchall():
            mem.setdefault(app, []).append(float(mb))
    apps = sorted(rows)
    offsets, minutes, counts = [0], [], []
    for app in apps:
        minutes.append(np.concatenate([m for m, _ in rows[app]]))
        counts.append(np.concatenate([c for _, c in rows[app]]))
        offsets.append(offsets[-1] + len(minutes[-1]))

    def main_trigger(app: str) -> int:
        v = votes.get(app)
        if not v:
            return TRIGGERS.index("others")
        # Most invocations wins; ties go to the trigger listed first, whatever order rows came in.
        known = {t if t in TRIGGERS else "others": 0 for t in v}
        for t, n in v.items():
            known[t if t in TRIGGERS else "others"] += n
        return min(TRIGGERS.index(t) for t in known if known[t] == max(known.values()))

    return Trace(
        apps=np.asarray(apps),
        memory_mb=np.asarray([np.median(mem[a]) if a in mem else np.nan for a in apps]),
        trigger=np.asarray([main_trigger(a) for a in apps], dtype=np.int8),
        offsets=np.asarray(offsets, dtype=np.int64),
        minutes=np.concatenate(minutes).astype(np.int32),
        counts=np.minimum(np.concatenate(counts), 2**31 - 1).astype(np.int32),
    )
