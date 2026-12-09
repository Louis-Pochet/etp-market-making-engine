"""Command-line entry point for the reproducible research demonstrations."""

import argparse
from importlib import import_module

COMMANDS = {
    "call-desk": "src.Desk.Demo",
    "put-desk": "src.Desk.Put_Warrant_Demo",
    "calibration": "src.Research.Delta_Policy_Calibration",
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
    module = import_module(COMMANDS[args.experiment])
    module.demo()


if __name__ == "__main__":
    main()
