"""CLI tests include a real subprocess smoke test (not mocked imports)."""

import subprocess
import sys

import pytest

from etp_market_making_engine import COMMANDS, main


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for name in COMMANDS:
        assert name in out


def test_cli_rejects_unknown_experiment():
    with pytest.raises(SystemExit) as exc:
        main(["unknown"])
    assert exc.value.code == 2


def test_cli_dispatches_to_selected_module(monkeypatch, tmp_path):
    called = []

    def fake_run(command, **kwargs):
        called.append((command, kwargs))
    monkeypatch.setattr("etp_market_making_engine.subprocess.run", fake_run)
    main(["calibration"])
    command, kwargs = called[0]
    assert command == [sys.executable, "-m", COMMANDS["calibration"]]
    assert kwargs["check"] is True
    assert (kwargs["cwd"] / "src" / "Research" / "Delta_Policy_Calibration.py").is_file()


def test_installed_cli_executes_real_desk_from_unrelated_directory(tmp_path):
    """Regression: console entry point must not fail with 'No module named src'."""
    result = subprocess.run(
        [
            sys.executable, "-c",
            "from etp_market_making_engine import main; main(['put-desk'])",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "Final cash=" in result.stdout
    assert "No module named 'src'" not in result.stderr
