"""Smoke tests for the installed command-line entry point."""
import pytest
from etp_market_making_engine import main, COMMANDS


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


def test_cli_dispatches_to_selected_demo(monkeypatch):
    called = []
    class FakeModule:
        @staticmethod
        def demo():
            called.append("ran")
    monkeypatch.setattr("etp_market_making_engine.import_module",
                        lambda name: FakeModule() if name == COMMANDS["calibration"] else None)
    main(["calibration"])
    assert called == ["ran"]
