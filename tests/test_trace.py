import tarfile

import numpy as np
import pytest

from sahaba import trace as tr


def write_day(folder, day, rows):
    """rows: (app, function, trigger, {minute: count})"""
    head = "HashOwner,HashApp,HashFunction,Trigger," + ",".join(str(m) for m in range(1, 1441))
    lines = [head]
    for app, fn, trig, calls in rows:
        counts = [0] * 1440
        for m, c in calls.items():
            counts[m] = c
        lines.append(f"o,{app},{fn},{trig}," + ",".join(map(str, counts)))
    (folder / f"invocations_per_function_md.anon.d{day:02d}.csv").write_text(
        "\n".join(lines) + "\n"
    )


def build(tmp_path):
    csv = tmp_path / "csv"
    csv.mkdir()
    for day in range(1, 15):
        rows = [
            ("A", "f1", "http", {0: 2, 5: 1}),
            ("A", "f2", "timer", {5: 3, 6: 1}),
            ("B", "g", "queue", {}),
        ]
        if day == 3:
            rows.append(("C", "h", "timer", {1439: 1}))
        write_day(csv, day, rows)
    for day in range(1, 13):
        (csv / f"app_memory_percentiles.anon.d{day:02d}.csv").write_text(
            f"HashOwner,HashApp,SampleCount,AverageAllocatedMb\no,A,1,100\no,C,1,{200 + day}\n"
        )
    return csv


def test_functions_are_summed_into_apps_minute_by_minute(tmp_path):
    t = tr.prepare(build(tmp_path))
    assert list(t.apps) == ["A", "C"]  # B never called
    m, c = t.of(0)
    assert list(m[:3]) == [0, 5, 6] and list(c[:3]) == [2, 4, 1]
    assert len(m) == 42 and m[-1] == 13 * 1440 + 6
    m, c = t.of(1)
    assert list(m) == [2 * 1440 + 1439] and t.trigger[1] == tr.TRIGGERS.index("timer")
    assert t.memory_mb[0] == 100 and t.memory_mb[1] == np.median([200 + d for d in range(1, 13)])


def test_main_trigger_is_the_one_with_most_calls(tmp_path):
    t = tr.prepare(build(tmp_path))
    assert tr.TRIGGERS[t.trigger[0]] == "timer"  # 4 calls a day against 3
    t.save(tmp_path / "t.npz")
    back = tr.Trace.load(tmp_path / "t.npz")
    assert (back.minutes == t.minutes).all() and (back.apps == t.apps).all()


def test_fetch_refuses_a_wrong_digest_and_skips_paths_in_the_archive(tmp_path, monkeypatch):
    good = tmp_path / "src"
    good.mkdir()
    (good / "a.csv").write_text("x\n")
    (good / "evil.csv").write_text("y\n")
    archive = tmp_path / "t.tar.xz"
    with tarfile.open(archive, "w:xz") as tar:
        tar.add(good / "a.csv", arcname="a.csv")
        tar.add(good / "evil.csv", arcname="../evil.csv")
    data = tmp_path / "data"
    data.mkdir()
    target = data / "azurefunctions-dataset2019.tar.xz"
    target.write_bytes(archive.read_bytes())
    monkeypatch.setattr(tr, "SHA256", tr.sha256(target))
    out = tr.fetch(data)
    assert (out / "a.csv").exists() and not (tmp_path / "evil.csv").exists()
    assert not (out / "evil.csv").exists()

    monkeypatch.setattr(tr, "SHA256", "0" * 64)
    monkeypatch.setattr(
        tr.urllib.request, "urlopen", lambda *a, **k: __import__("io").BytesIO(b"tampered")
    )
    with pytest.raises(RuntimeError, match="digest"):
        tr.fetch(data)
