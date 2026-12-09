"""Reproducibility and integration checks for the random-session mode."""
import subprocess
import sys

import pytest

from src.Research.Random_Session import run


def test_same_seed_replays_identical_session():
    a = run(12345, 5)
    b = run(12345, 5)
    assert a["rows"] == b["rows"]
    assert a["pnl"] == b["pnl"]


def test_different_seeds_generate_different_market_paths():
    a = run(12345, 5)
    b = run(67890, 5)
    assert [r["spot"] for r in a["rows"]] != [r["spot"] for r in b["rows"]]


@pytest.mark.parametrize("seed,events", [(True, 5), (1, 0), (1, True)])
def test_invalid_arguments_rejected(seed, events):
    with pytest.raises(ValueError):
        run(seed, events)


def test_cli_random_session_real_subprocess(tmp_path):
    result = subprocess.run(
        [sys.executable, "-c",
         "from etp_market_making_engine import main; main(['random-session'])"],
        cwd=tmp_path, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "RANDOM STOCHASTIC SESSION" in result.stdout
    assert "Replay:" in result.stdout


def test_explicit_seed_replays_cli_output(tmp_path):
    command = [sys.executable, "-m", "src.Research.Random_Session", "--seed", "20261209", "--events", "4"]
    # Module invocation uses the repository root, not tmp_path.
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    a = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=60)
    b = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=60)
    assert a.returncode == b.returncode == 0, a.stderr
    assert a.stdout == b.stdout
