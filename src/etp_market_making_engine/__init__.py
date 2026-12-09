"""Command-line entry point for the reproducible research demonstrations."""

import argparse
from pathlib import Path
import subprocess
import sys

COMMANDS = {
    "call-desk": "src.Desk.Demo",
    "put-desk": "src.Desk.Put_Warrant_Demo",
    "calibration": "src.Research.Delta_Policy_Calibration",
    "random-session": "src.Research.Random_Session",
    "discrete-hedging": "src.Research.Discrete_Hedging_Study",
}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(
        prog="etp-market-making-engine",
        description="Synthetic warrant market making: desk demos and quantitative research.",
    )
    parser.add_argument(
        "experiment",
        choices=tuple(COMMANDS),
        help="Choose a reproducible synthetic desk or research experiment.",
    )
    args = parser.parse_args(argv)
    # Legacy research modules use absolute `src.*` imports. They are run
    # from the repository root, even when the installed CLI is invoked elsewhere.
    repo_root = Path(__file__).resolve().parents[2]
    module_file = repo_root / (COMMANDS[args.experiment].replace(".", "/") + ".py")
    if not module_file.is_file():
        parser.error("Research source tree not found; run from a source checkout")
    subprocess.run(
        [sys.executable, "-m", COMMANDS[args.experiment]],
        cwd=repo_root,
        check=True,
    )


if __name__ == "__main__":
    main()
