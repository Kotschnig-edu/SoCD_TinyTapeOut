"""Command line interface of the golden model.

Step 0 only provides the skeleton (``--version``, ``--help``) and a ``params``
subcommand that prints the central parameter set. Further subcommands
(``run``, ``budget``, ``export``, ...) are added in later steps.
"""

import argparse
from collections.abc import Sequence

from achtung import __version__, params

# Names printed by the ``params`` subcommand, in display order.
_PARAM_NAMES: tuple[str, ...] = (
    "FIELD_W",
    "FIELD_H",
    "CELL_PX",
    "CELL_BITS",
    "FRAC_BITS",
    "ANGLE_BITS",
    "MAX_PLAYERS",
    "CLK_HZ",
    "SCK_DIV",
    "SCK_HZ",
    "SRAM_BYTES",
    "SPEED_Q",
    "TURN_STEP",
    "HOLE_INTERVAL_MIN",
    "HOLE_INTERVAL_MASK",
    "HOLE_LEN",
    "HOLE_COLLIDES",
    "CONNECTIVITY",
    "MARGIN",
    "MIN_START_DIST",
    "X_INT_BITS",
    "Y_INT_BITS",
    "ANGLE_STEPS",
    "FIELD_CELLS",
    "FIELD_BYTES",
    "LINE_BYTES",
    "SRAM_ADDR_BITS",
)


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="achtung",
        description="Golden model of 'Achtung, die Kurve!' for Tiny Tapeout.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.add_parser("params", help="print the central parameter set")
    return parser


def format_params() -> str:
    """Return the parameter set as aligned ``NAME = value`` lines."""
    width = max(len(name) for name in _PARAM_NAMES)
    lines = [f"{name.ljust(width)} = {getattr(params, name)!r}" for name in _PARAM_NAMES]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "params":
        print(format_params())
        return 0
    parser.print_help()
    return 0
