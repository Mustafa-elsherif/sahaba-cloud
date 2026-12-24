import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def sim():
    """Build the simulator once and point the package at it."""
    if not os.environ.get("SAHABA_SIM"):
        if shutil.which("make") is None:
            pytest.skip("make is not installed")
        subprocess.run(["make", "-s", "-C", str(ROOT)], check=True)  # noqa: S603, S607
        os.environ["SAHABA_SIM"] = str(ROOT / "sahaba-sim")
    return os.environ["SAHABA_SIM"]
