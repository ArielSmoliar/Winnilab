"""Exercise the camera starter from a clean interpreter with no installed packages."""
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "camera.py"


def run(*args):
    return subprocess.run([sys.executable, "-I", "-S", str(SCRIPT), *args],
                          text=True, capture_output=True, timeout=30)


@pytest.mark.parametrize("stock,count,goal", [("1", 1, "PASS"), ("4", 2, "FAIL")])
def test_stock_distinguishes_attempts_from_purchases(stock, count, goal):
    result = run("--stock", stock)
    assert result.returncode == 0, result.stderr
    assert f"Buy again | checkout attempts: 2 | purchases: {count} | purchase goal: {goal}" in result.stdout
    assert ("ran out" in result.stdout) == (count == 1)
    assert "Check the order again | checkout attempts: 1 | purchases: 1" in result.stdout
    assert "Retry with duplicate protection | checkout attempts: 2 | purchases: 1" in result.stdout
    assert "verified" not in result.stdout


@pytest.mark.parametrize("args", [("--stock", "0"), ("--stock", "-1"), ("--stock", "1", "camera.json")])
def test_invalid_experiment(args):
    assert run(*args).returncode == 2
