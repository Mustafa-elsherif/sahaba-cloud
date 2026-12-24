import json

import pytest

from sahaba import cli
from sahaba.sim import write_bin

from .test_parity import synthetic


@pytest.fixture
def data(sim, tmp_path):
    t = synthetic(3, 40)
    t.save(tmp_path / "apps.npz")
    write_bin(t, tmp_path / "apps.bin")
    return tmp_path


def test_run_prints_a_policy_relative_to_fixed_10(data, capsys):
    assert cli.main(["--data", str(data), "run", "fixed", "10", "--json"]) == 0
    row = json.loads(capsys.readouterr().out)["fixed 10"]
    assert row["memory"] == 1.0 and 0 <= row["cold_p75"] <= 100


def test_compare_lists_four_policies(data, capsys):
    assert cli.main(["--data", str(data), "compare"]) == 0
    out = capsys.readouterr().out
    assert all(p in out for p in cli.COMPARE)


@pytest.mark.parametrize(
    "policy", [["fixd", "10"], ["fixed"], ["hybrid", "5", "99"], ["tuned", "x"]]
)
def test_bad_policies_are_refused(data, capsys, policy):
    assert cli.main(["--data", str(data), "run", *policy]) == 2
    assert "sahaba:" in capsys.readouterr().err


def test_missing_data_says_what_to_run(tmp_path, capsys):
    assert cli.main(["--data", str(tmp_path), "compare"]) == 2
    assert "sahaba prepare" in capsys.readouterr().err
